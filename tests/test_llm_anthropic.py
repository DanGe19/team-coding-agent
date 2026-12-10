"""The Claude API backend (llm_type "anthropic"): request shape, usage with prompt caching, and the
places that choose a backend. No network: a stub client, and for one test the real SDK on a mock
transport, so the exact HTTP request is checked."""
import base64
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments"))

from waa.llm import (API_KEY_ENV, AnthropicLanguageModel, Usage, api_model_id,  # noqa: E402
                     create_language_model)
from tests.test_vision_llm import tiny_png  # noqa: E402

HAIKU = "us.anthropic.claude-haiku-4-5-20251001-v1:0"


def reply(text, stop="end_turn", inp=100, out=20, read=None, write=None):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason=stop,
                           usage=SimpleNamespace(input_tokens=inp, output_tokens=out,
                                                 cache_read_input_tokens=read, cache_creation_input_tokens=write))


class StubClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.replies.pop(0)


class TestRequest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_llm_anthropic_"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_messages_are_shaped_like_the_bedrock_ones(self):
        png = self.dir / "shot.png"
        tiny_png(png)
        client = StubClient([reply("ok")])
        llm = AnthropicLanguageModel(HAIKU, client=client)
        llm.generate([
            {"role": "system", "content": "You are a coding agent."},
            {"role": "user", "content": "Build the app."},
            {"role": "assistant", "content": '<tool_call>{"tool": "fs.read"}</tool_call>'},
            {"role": "tool", "content": "file contents"},
            {"role": "user", "content": [{"text": "Look:"}, {"image_path": str(png)}]},
        ])
        req = client.calls[0]
        self.assertEqual(req["model"], "claude-haiku-4-5")
        self.assertEqual((req["max_tokens"], req["stop_sequences"]), (6000, ["</tool_call>"]))
        self.assertEqual(req["extra_body"], {"temperature": 0.0})          # same sampling as the Bedrock runs
        self.assertEqual(req["system"], [{"type": "text", "text": "You are a coding agent."}])
        self.assertEqual([m["role"] for m in req["messages"]], ["user", "assistant", "user"])
        tool_turn = req["messages"][2]["content"]                          # tool result and next user turn merged
        self.assertEqual(tool_turn[0], {"type": "text", "text": "Tool result: file contents"})
        self.assertEqual(tool_turn[1], {"type": "text", "text": "Look:"})
        image = tool_turn[2]
        self.assertEqual(image["type"], "image")
        self.assertEqual(image["source"]["media_type"], "image/png")
        self.assertEqual(base64.b64decode(image["source"]["data"]), png.read_bytes())
        self.assertEqual(image["cache_control"], {"type": "ephemeral"})    # only the last block is marked
        self.assertNotIn("cache_control", tool_turn[0])

    def test_a_conversation_ending_with_the_model_gets_a_user_turn_and_blank_text_a_placeholder(self):
        client = StubClient([reply("ok")])
        AnthropicLanguageModel(HAIKU, client=client, cache=False).generate(
            [{"role": "user", "content": "   "}, {"role": "assistant", "content": "thinking"}])
        msgs = client.calls[0]["messages"]
        self.assertEqual(msgs[0]["content"], [{"type": "text", "text": "(empty)"}])
        self.assertEqual(msgs[-1], {"role": "user", "content": [{"type": "text", "text": "Continue."}]})
        self.assertNotIn("system", client.calls[0])
        self.assertFalse(any("cache_control" in b for m in msgs for b in m["content"]))

    def test_reply_text_usage_and_stop_tag(self):
        client = StubClient([reply('<tool_call>{"tool": "fs.read"}', stop="stop_sequence", inp=100, out=50,
                                   read=8000, write=1900),
                             reply("<terminate>", inp=10, out=5)])
        llm = AnthropicLanguageModel(HAIKU, client=client)
        self.assertEqual(llm.generate([{"role": "user", "content": "go"}]), '<tool_call>{"tool": "fs.read"}</tool_call>')
        self.assertEqual(llm.generate([{"role": "user", "content": "go"}]), "<terminate>")
        snap = llm.usage.snapshot()
        self.assertEqual((snap["calls"], snap["input_tokens"], snap["output_tokens"]), (2, 10010, 55))
        self.assertEqual((snap["cache_read_tokens"], snap["cache_write_tokens"]), (8000, 1900))
        # 110 uncached + 8000 x 0.1 + 1900 x 1.25 input-equivalent tokens at $1/M, 55 output tokens at $5/M
        self.assertAlmostEqual(snap["cost_usd"], (110 + 800 + 2375) / 1e6 + 55 * 5 / 1e6, places=6)
        self.assertAlmostEqual(snap["uncached_cost_usd"], 10010 / 1e6 + 55 * 5 / 1e6, places=6)


class TestUsage(unittest.TestCase):
    def test_bedrock_usage_is_unchanged(self):
        u = Usage(HAIKU)
        u.record(1000, 100, 5.0)
        self.assertEqual(u.last, {"input_tokens": 1000, "output_tokens": 100, "latency_ms": 5.0, "cost_usd": 0.0015})
        self.assertNotIn("cache_read_tokens", u.snapshot())
        self.assertEqual(sorted(u.diff({})), sorted(["model", "cost_is_estimate", "calls", "input_tokens",
                                                       "output_tokens", "total_tokens", "latency_ms", "cost_usd"]))

    def test_diff_carries_the_cache_fields(self):
        u = Usage("claude-haiku-4-5")
        u.record(1000, 10, 1.0)
        before = u.snapshot()
        u.record(5000, 10, 1.0, cache_read=4000, cache_write=500)
        d = u.diff(before)
        self.assertEqual((d["calls"], d["input_tokens"], d["cache_read_tokens"], d["cache_write_tokens"]),
                         (1, 5000, 4000, 500))


class TestChoosingTheBackend(unittest.TestCase):
    def test_model_ids(self):
        self.assertEqual(api_model_id(HAIKU), "claude-haiku-4-5")
        self.assertEqual(api_model_id("us.anthropic.claude-sonnet-4-6"), "claude-sonnet-4-6")
        self.assertEqual(api_model_id("claude-haiku-4-5"), "claude-haiku-4-5")

    def test_the_key_comes_only_from_its_own_variable(self):
        env = {k: v for k, v in os.environ.items() if k != API_KEY_ENV}
        env["ANTHROPIC_API_KEY"] = "must-not-be-used"
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaises(ValueError) as e:
                AnthropicLanguageModel(HAIKU)
            self.assertIn(API_KEY_ENV, str(e.exception))

    def test_agent_critic_and_factory_pick_the_api(self):
        from waa.agent import Agent
        from waa.vision_critic import CRITIC_MODEL, make_critic_llm
        with mock.patch.dict(os.environ, {API_KEY_ENV: "test-key"}):
            llm = create_language_model({"llm_type": "anthropic", "model": HAIKU})
            self.assertIsInstance(llm, AnthropicLanguageModel)
            self.assertEqual(llm.model_name, "claude-haiku-4-5")
            agent = Agent.__new__(Agent)
            agent.config = {"llm_type": "anthropic", "model": HAIKU}
            self.assertIsInstance(agent.initialize_llm(), AnthropicLanguageModel)
            critic = make_critic_llm({"llm_type": "anthropic", "vision": {}})
            self.assertIsInstance(critic, AnthropicLanguageModel)
            self.assertEqual(critic.model_name, api_model_id(CRITIC_MODEL))

    def test_runner_switches_the_backend(self):
        import run_experiments as runner
        cfg = {"llm_type": "bedrock"}
        runner.set_backend(cfg, "anthropic")
        self.assertEqual(cfg["llm_type"], "anthropic")
        cfg = {"llm_type": "bedrock"}
        runner.set_backend(cfg, "bedrock")
        self.assertEqual(cfg["llm_type"], "bedrock")
        cfg = {"llm_type": "mock"}
        runner.set_backend(cfg, "anthropic", dry_run=True)       # a dry run keeps its scripted model
        self.assertEqual(cfg["llm_type"], "mock")
        self.assertEqual(runner.BACKEND_KEYS["anthropic"], API_KEY_ENV)


class TestRealSdkOnAMockTransport(unittest.TestCase):
    """The real SDK sends our request: checks the HTTP body and headers, and parses a canned reply."""

    def test_http_request(self):
        try:
            import anthropic
            import httpx2
        except ImportError:
            self.skipTest("anthropic SDK not installed")
        seen = {}

        def handler(request):
            seen["url"] = str(request.url)
            seen["headers"] = dict(request.headers)
            seen["body"] = json.loads(request.content)
            return httpx2.Response(200, json={
                "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-haiku-4-5",
                "content": [{"type": "text", "text": '<tool_call>{"tool": "x"}'}],
                "stop_reason": "stop_sequence", "stop_sequence": "</tool_call>",
                "usage": {"input_tokens": 12, "output_tokens": 7, "cache_read_input_tokens": 4096,
                          "cache_creation_input_tokens": 0}})

        client = anthropic.Anthropic(api_key="test-key", max_retries=0,
                                     http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
        llm = AnthropicLanguageModel(HAIKU, client=client)
        text = llm.generate([{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}])
        self.assertEqual(text, '<tool_call>{"tool": "x"}</tool_call>')
        self.assertTrue(seen["url"].endswith("/v1/messages"))
        self.assertEqual(seen["headers"].get("anthropic-version"), "2023-06-01")   # the version that takes temperature
        body = seen["body"]
        self.assertEqual(body["temperature"], 0.0)
        self.assertEqual(body["model"], "claude-haiku-4-5")
        self.assertEqual(body["messages"][-1]["content"][-1]["cache_control"], {"type": "ephemeral"})
        self.assertEqual(llm.usage.snapshot()["input_tokens"], 12 + 4096)


if __name__ == "__main__":
    unittest.main()
