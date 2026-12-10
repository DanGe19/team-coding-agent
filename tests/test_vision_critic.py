"""Vision, part 3: the critic's three steps (ask, look, judge) with a scripted model, and its parsers."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.llm import MockLanguageModel
from waa.vision import Capture, Shot
from waa.vision_critic import (ASK_SYSTEM, JUDGE_SYSTEM, LOOK_SYSTEM, coverage, critique, make_critic_llm,
                               parse_questions, parse_verdict)
from tests.test_vision_llm import tiny_png

SPEC = "# Demo\n\nThe board has three columns. SECRET-SPEC-MARKER"
QUESTIONS = '["How many columns does the board have?", "What is written above each column?"]'
NOTES = "LAYOUT: two columns.\nANSWERS:\n1. Two.\n2. To Do, Done."
FAIL = json.dumps({"checks": [{"requirement": "three columns", "met": "no", "evidence": "two columns"}],
                   "issues": [{"severity": "high", "selector": ".column", "what": "Only two columns are drawn.",
                               "how_to_fix": "Render the Doing column."}], "verdict": "fail"})
PASS = '{"checks": [], "issues": [], "verdict": "pass"}'


class RecordingModel(MockLanguageModel):
    def __init__(self, responses):
        super().__init__(responses)
        self.seen = []

    def generate(self, messages):
        self.seen.append(messages)
        return super().generate(messages)


def text_of(messages) -> str:
    """Everything a call sent, with images shown as a marker."""
    parts = []
    for m in messages:
        content = m["content"]
        for item in content if isinstance(content, list) else [content]:
            parts.append(item if isinstance(item, str) else item.get("text", "<image>"))
    return "\n".join(parts)


class CriticTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_critic_"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def shot(self, view="board", width=1280, tile=1, tiles=1, page_height=800):
        path = self.dir / f"{view}_{width}_{tile}.png"
        tiny_png(path)
        return Shot(view=view, width=width, tile=tile, tiles=tiles, path=str(path), url="http://localhost:3000/",
                    viewport={"width": width, "height": 800}, y=(tile - 1) * 800, height=800,
                    page_height=page_height)

    def capture(self, views=("board",), findings=()):
        cap = Capture()
        for name in views:
            cap.views.append({"name": name, "path": "/", "seeded": "SEEDED-DATA-MARKER", "widths": [1280, 800]})
            cap.shots += [self.shot(name, 1280), self.shot(name, 800)]
        cap.findings = list(findings)
        return cap


class TestCritique(CriticTestCase):
    def test_three_steps_and_what_each_one_sees(self):
        llm = RecordingModel([QUESTIONS, NOTES, FAIL])
        finding = {"kind": "overlap", "view": "board", "width": 800, "count": 1, "selector": ".card",
                   "other": ".card", "text": "", "tile": 1, "details": ["overlaps .card by 20x20px"]}
        result = critique(self.capture(findings=[finding]), SPEC, llm)

        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["issues"], [{"severity": "high", "selector": ".column", "view": "board",
                                             "what": "Only two columns are drawn.",
                                             "how_to_fix": "Render the Doing column."}])
        self.assertEqual(result["usage"]["calls"], 3)
        self.assertEqual(result["views"][0]["notes"], NOTES)
        self.assertEqual(len(result["views"][0]["questions"]), 2)

        ask, look, judge = llm.seen
        # ask: specification, no images
        self.assertEqual(ask[0]["content"], ASK_SYSTEM)
        self.assertIn("SECRET-SPEC-MARKER", text_of(ask))
        self.assertNotIn("<image>", text_of(ask))
        # look: both images and the questions, but neither the specification nor the seeded data
        self.assertEqual(look[0]["content"], LOOK_SYSTEM)
        self.assertEqual(text_of(look).count("<image>"), 2)
        self.assertIn("1. How many columns does the board have?", text_of(look))
        self.assertNotIn("SECRET-SPEC-MARKER", text_of(look))
        self.assertNotIn("SEEDED-DATA-MARKER", text_of(look))
        # judge: specification, notes and measurements as text, no images
        self.assertEqual(judge[0]["content"], JUDGE_SYSTEM)
        for expected in ("SECRET-SPEC-MARKER", "SEEDED-DATA-MARKER", "LAYOUT: two columns.", "[overlap]"):
            self.assertIn(expected, text_of(judge))
        self.assertNotIn("<image>", text_of(judge))
        self.assertEqual(llm.images_received, 2)

    def test_questions_are_cached_between_rounds(self):
        llm = RecordingModel([QUESTIONS, NOTES, FAIL, NOTES, PASS])
        cache = {}
        first = critique(self.capture(), SPEC, llm, questions=cache)
        second = critique(self.capture(), SPEC, llm, questions=cache)
        self.assertEqual((first["verdict"], second["verdict"]), ("fail", "pass"))
        self.assertEqual(list(cache), ["board"])
        self.assertEqual(llm.call_count, 5)                      # the second round asked nothing
        self.assertEqual((first["usage"]["calls"], second["usage"]["calls"]), (3, 2))

    def test_views_are_reviewed_one_by_one(self):
        llm = RecordingModel([QUESTIONS, NOTES, PASS, QUESTIONS, NOTES, FAIL])
        result = critique(self.capture(views=("board", "map")), SPEC, llm)
        self.assertEqual([v["verdict"] for v in result["views"]], ["pass", "fail"])
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual([i["view"] for i in result["issues"]], ["map"])
        only = critique(self.capture(views=("board", "map")), SPEC, RecordingModel([QUESTIONS, NOTES, PASS]),
                        only_views=["map"])
        self.assertEqual([v["view"] for v in only["views"]], ["map"])

    def test_probe_only_and_image_only(self):
        finding = {"kind": "h-overflow", "view": "board", "width": 800, "count": 1, "selector": "body",
                   "other": "", "text": "", "tile": None, "details": ["page is 300px wider than the window"]}
        # probe only: a single text call; without any measurement, no call at all
        llm = RecordingModel([FAIL])
        result = critique(self.capture(findings=[finding]), SPEC, llm, use_images=False)
        self.assertEqual((result["verdict"], llm.call_count, llm.images_received), ("fail", 1, 0))
        self.assertIn("No screenshots were inspected", text_of(llm.seen[0]))
        llm = RecordingModel([FAIL])
        result = critique(self.capture(), SPEC, llm, use_images=False)
        self.assertEqual((result["verdict"], llm.call_count), ("pass", 0))
        self.assertTrue(result["views"][0]["skipped"])
        # image only: the measurement is withheld from the judge
        llm = RecordingModel([QUESTIONS, NOTES, PASS])
        critique(self.capture(findings=[finding]), SPEC, llm, use_probe=False)
        self.assertNotIn("h-overflow", text_of(llm.seen[2]))
        self.assertIn("No measurements were taken", text_of(llm.seen[2]))

    def test_one_retry_then_error(self):
        llm = RecordingModel([QUESTIONS, NOTES, "It looks fine to me.", PASS])
        result = critique(self.capture(), SPEC, llm)
        self.assertEqual((result["verdict"], llm.call_count), ("pass", 4))
        self.assertIn("could not be used", text_of(llm.seen[3]))

        llm = RecordingModel([QUESTIONS, NOTES, "no json", "still none"])
        result = critique(self.capture(), SPEC, llm)
        self.assertEqual(result["verdict"], "error")
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["views"][0]["verdict"], "error")

    def test_unusable_questions_do_not_stop_the_review(self):
        llm = RecordingModel(["no list here", "none again", NOTES, PASS])
        result = critique(self.capture(), SPEC, llm)
        self.assertEqual(result["verdict"], "pass")
        self.assertEqual(result["views"][0]["questions"], [])
        self.assertNotIn("ANSWERS", text_of(llm.seen[2]))        # the look step ran without questions

    def test_coverage_note_for_a_page_cut_short(self):
        full = [self.shot(tile=1, tiles=2, page_height=1600), self.shot(tile=2, tiles=2, page_height=1600)]
        self.assertEqual(coverage(full), "")
        cut = [self.shot(tile=1, tiles=3, page_height=4047), self.shot(tile=3, tiles=3, page_height=4047)]
        self.assertIn("4047px tall and only the top 2400px", coverage(cut))

        cap = Capture(views=[{"name": "board", "path": "/", "seeded": "", "widths": [1280]}], shots=cut)
        llm = RecordingModel([QUESTIONS, NOTES, PASS])
        critique(cap, SPEC, llm)
        self.assertIn("only the top 2400px", text_of(llm.seen[1]))
        self.assertIn("only the top 2400px", text_of(llm.seen[2]))


class TestParsers(unittest.TestCase):
    def test_parse_verdict_derives_the_verdict_from_the_issues(self):
        claimed_pass = ('```json\n{"issues": [{"severity": "HIGH", "what": "tabs overlap"}], "verdict": "pass"}\n```')
        result = parse_verdict(claimed_pass)
        self.assertEqual(result["verdict"], "fail")
        self.assertEqual(result["issues"][0], {"severity": "high", "selector": "", "what": "tabs overlap",
                                               "how_to_fix": ""})
        only_medium = parse_verdict('Here: {"issues": [{"severity": "medium", "what": "x"}], "verdict": "fail"}')
        self.assertEqual(only_medium["verdict"], "pass")
        self.assertEqual(parse_verdict(PASS), {"verdict": "pass", "issues": [], "checks": []})

    def test_parse_verdict_refuses_bad_replies(self):
        for bad in ["", "looks good", '{"verdict": "pass"}', '{"issues": "none"}',
                    '{"issues": [{"severity": "critical", "what": "x"}]}', '{"issues": [{"severity": "high"}]}',
                    '{"issues": [}']:
            with self.assertRaises(ValueError, msg=bad):
                parse_verdict(bad)

    def test_parse_questions(self):
        self.assertEqual(parse_questions('```json\n["a?", " b? "]\n```'), ["a?", "b?"])
        self.assertEqual(len(parse_questions(json.dumps([f"q{i}?" for i in range(20)]))), 8)
        for bad in ["", "1. a?\n2. b?", '["a?", 3]', '{"questions": []}']:
            with self.assertRaises(ValueError, msg=bad):
                parse_questions(bad)

    def test_make_critic_llm_is_a_separate_mock_in_mock_mode(self):
        llm = make_critic_llm({"llm_type": "mock", "vision": {"mock_responses": ["x"]}})
        self.assertIsInstance(llm, MockLanguageModel)
        self.assertEqual(llm.generate([{"role": "user", "content": "hi"}]), "x")


if __name__ == "__main__":
    unittest.main()
