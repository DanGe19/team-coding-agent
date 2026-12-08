"""Prompt caching on Bedrock: where the cache points go, how cached tokens are counted, and how the
experiment runner reports a cached run (a scripted client, no API calls)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments"))
import run_experiments as runner  # noqa: E402
from waa.llm import BEDROCK_CACHE_ENV, BedrockLanguageModel  # noqa: E402

HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
POINT = {"cachePoint": {"type": "default"}}


class FakeBedrock:
    """Stands in for the boto3 client: keeps the requests and answers with the given usage records."""

    def __init__(self, usages):
        self.usages = list(usages)
        self.requests = []

    def converse(self, **request):
        self.requests.append(json.loads(json.dumps(request)))     # a copy, as it was sent
        return {"output": {"message": {"content": [{"text": "ok"}]}}, "stopReason": "end_turn",
                "usage": self.usages.pop(0), "metrics": {"latencyMs": 10}}


def conversation():
    return [{"role": "system", "content": "You build web apps."},
            {"role": "user", "content": "the task"},
            {"role": "assistant", "content": "<tool_call>1</tool_call>"},
            {"role": "tool", "content": "result 1"},
            {"role": "assistant", "content": "<tool_call>2</tool_call>"},
            {"role": "tool", "content": "result 2"}]


class TestBedrockPromptCache(unittest.TestCase):
    def test_off_by_default_nothing_changes(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(BEDROCK_CACHE_ENV, None)
            client = FakeBedrock([{"inputTokens": 100, "outputTokens": 20, "totalTokens": 120}])
            llm = BedrockLanguageModel(HAIKU, client=client)
            self.assertFalse(llm.cache)
            llm.generate(conversation())
        blocks = [b for m in client.requests[0]["messages"] for b in m["content"]]
        self.assertNotIn(POINT, blocks)
        snap = llm.usage.snapshot()
        self.assertEqual((snap["input_tokens"], snap["output_tokens"], snap["total_tokens"]), (100, 20, 120))
        self.assertNotIn("cache_read_tokens", snap)
        self.assertNotIn("uncached_cost_usd", snap)

    def test_the_environment_switches_it_on(self):
        with mock.patch.dict(os.environ, {BEDROCK_CACHE_ENV: "1"}):
            self.assertTrue(BedrockLanguageModel(HAIKU, client=FakeBedrock([])).cache)
            self.assertFalse(BedrockLanguageModel(HAIKU, client=FakeBedrock([]), cache=False).cache)
        with mock.patch.dict(os.environ, {BEDROCK_CACHE_ENV: "0"}):
            self.assertFalse(BedrockLanguageModel(HAIKU, client=FakeBedrock([])).cache)

    def test_the_last_two_user_turns_end_in_a_cache_point(self):
        client = FakeBedrock([{"inputTokens": 3, "outputTokens": 5, "cacheReadInputTokens": 0,
                               "cacheWriteInputTokens": 9000}])
        llm = BedrockLanguageModel(HAIKU, client=client, cache=True)
        llm.generate(conversation())
        sent = client.requests[0]
        self.assertEqual(sent["system"], [{"text": "You build web apps."}])
        users = [m for m in sent["messages"] if m["role"] == "user"]
        self.assertEqual(len(users), 3)
        self.assertNotIn(POINT, users[0]["content"])
        self.assertEqual(users[1]["content"], [{"text": "Tool result: result 1"}, POINT])
        self.assertEqual(users[2]["content"], [{"text": "Tool result: result 2"}, POINT])
        # without the points the request is the one an uncached model sends
        plain = FakeBedrock([{"inputTokens": 1, "outputTokens": 1}])
        BedrockLanguageModel(HAIKU, client=plain, cache=False).generate(conversation())
        for m in sent["messages"]:
            m["content"] = [b for b in m["content"] if b != POINT]
        self.assertEqual(sent, plain.requests[0])

    def test_a_single_user_turn_gets_one_point(self):
        client = FakeBedrock([{"inputTokens": 50, "outputTokens": 5}])
        BedrockLanguageModel(HAIKU, client=client, cache=True).generate(conversation()[:2])
        self.assertEqual(client.requests[0]["messages"], [{"role": "user", "content": [{"text": "the task"}, POINT]}])

    def test_cached_tokens_stay_in_the_prompt_count_and_are_priced_apart(self):
        client = FakeBedrock([
            {"inputTokens": 3, "outputTokens": 5, "cacheReadInputTokens": 0, "cacheWriteInputTokens": 8936},
            {"inputTokens": 3, "outputTokens": 5, "cacheReadInputTokens": 8936, "cacheWriteInputTokens": 22}])
        llm = BedrockLanguageModel(HAIKU, client=client, cache=True)
        llm.generate(conversation()[:2])
        self.assertEqual(llm.usage.last["input_tokens"], 8939)
        self.assertEqual((llm.usage.last["cache_read_tokens"], llm.usage.last["cache_write_tokens"]), (0, 8936))
        llm.generate(conversation()[:4])
        snap = llm.usage.snapshot()
        self.assertEqual((snap["input_tokens"], snap["output_tokens"], snap["total_tokens"]), (17900, 10, 17910))
        self.assertEqual((snap["cache_read_tokens"], snap["cache_write_tokens"]), (8936, 8958))
        # Haiku 4.5: $1 per million input, $5 per million output; a read costs 0.1x, a write 1.25x
        self.assertAlmostEqual(snap["uncached_cost_usd"], (17900 * 1.0 + 10 * 5.0) / 1e6, places=6)
        billed = (6 + 8936 * 0.1 + 8958 * 1.25) * 1.0 / 1e6 + 10 * 5.0 / 1e6
        self.assertAlmostEqual(snap["cost_usd"], billed, places=6)
        self.assertLess(snap["cost_usd"], snap["uncached_cost_usd"])


class TestRunnerReportsACachedRun(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_bedrock_cache_"))
        (self.dir / ".waa").mkdir()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, name, data):
        (self.dir / ".waa" / name).write_text(json.dumps(data))

    def test_columns(self):
        i = runner.CSV_FIELDS.index
        self.assertEqual(i("cache_read_tokens"), i("cost_usd") + 1)
        self.assertEqual(i("billed_cost_usd"), i("cost_usd") + 2)

    def test_cost_is_the_list_price_and_the_discounted_cost_is_kept_next_to_it(self):
        self.write("config.json", {"vision": {"enabled": True}})
        self.write("usage.json", [
            {"role": "agent", "model": "m", "calls": 20, "input_tokens": 100000, "output_tokens": 2000,
             "total_tokens": 102000, "cost_usd": 0.03, "cache_read_tokens": 90000, "cache_write_tokens": 9000,
             "uncached_cost_usd": 0.11, "turns": 20, "terminated": True},
            {"role": "vision", "model": "m", "calls": 5, "input_tokens": 400, "output_tokens": 50,
             "total_tokens": 450, "cost_usd": 0.04, "checks": 1, "rounds": 0}])        # nothing cached here
        self.write("vision.json", {"gate_fired": True, "checks": 1, "rounds": 0, "errors": 0, "issues_first": 0,
                                   "final_verdict": "pass",
                                   "usage": {"cost_usd": 0.02, "uncached_cost_usd": 0.04}})
        m = runner.collect_metrics(self.dir)
        self.assertEqual((m["input_tokens"], m["total_tokens"], m["cache_read_tokens"]), (100400, 102450, 90000))
        self.assertEqual((m["cost_usd"], m["billed_cost_usd"]), (0.15, 0.07))
        self.assertEqual(m["vision_cost_usd"], 0.04)

    def test_a_run_without_the_cache_has_one_cost(self):
        self.write("config.json", {})
        self.write("usage.json", [{"role": "agent", "model": "m", "calls": 3, "input_tokens": 900,
                                   "output_tokens": 100, "total_tokens": 1000, "cost_usd": 0.5, "turns": 3,
                                   "terminated": True}])
        m = runner.collect_metrics(self.dir)
        self.assertEqual((m["cost_usd"], m["billed_cost_usd"], m["cache_read_tokens"]), (0.5, 0.5, 0))


if __name__ == "__main__":
    unittest.main()
