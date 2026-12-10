from typing import List, Dict, Any, Optional
from pathlib import Path
import base64
import json
import os
import re
import time


# USD per 1M tokens (input, output). Used only for an *estimated* cost figure;
# override with "pricing": {"input_per_m": ..., "output_per_m": ...} in config.
DEFAULT_PRICING = {
    "us.anthropic.claude-sonnet-4-6": (3.0, 15.0),
    "us.anthropic.claude-haiku-4-5": (1.0, 5.0),
    "us.anthropic.claude-haiku-4-5-20251001-v1:0": (1.0, 5.0),
    "us.anthropic.claude-opus-4-6": (15.0, 75.0),
    # the same models on the Claude API (AnthropicLanguageModel)
    "claude-haiku-4-5": (1.0, 5.0),
    "claude-sonnet-4-6": (3.0, 15.0),
}
# Prompt caching (Claude API, and Bedrock when it is switched on): a cache read costs 0.1x the input price,
# a 5-minute cache write 1.25x.
CACHE_READ_FACTOR = 0.1
CACHE_WRITE_FACTOR = 1.25


class Usage:
    """Token/latency accounting shared by all LanguageModel implementations."""

    def __init__(self, model_name: str = "", pricing: Optional[Dict[str, float]] = None):
        self.model_name = model_name
        if pricing:
            self.input_per_m = float(pricing.get("input_per_m", 0.0))
            self.output_per_m = float(pricing.get("output_per_m", 0.0))
        else:
            self.input_per_m, self.output_per_m = DEFAULT_PRICING.get(model_name, (0.0, 0.0))
        self.calls = 0
        self.input_tokens = 0          # the whole prompt, cached parts included
        self.output_tokens = 0
        self.cache_read_tokens = 0     # parts of input_tokens read from the prompt cache
        self.cache_write_tokens = 0    # parts of input_tokens written to the prompt cache
        self.latency_ms = 0.0
        self.last: Dict[str, Any] = {}

    def record(self, input_tokens: int, output_tokens: int, latency_ms: float,
               cache_read: int = 0, cache_write: int = 0) -> Dict[str, Any]:
        """One call. input_tokens is the whole prompt; cache_read and cache_write are the parts of it
        that the prompt cache served or stored, which are priced differently."""
        self.calls += 1
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.cache_read_tokens += cache_read
        self.cache_write_tokens += cache_write
        self.latency_ms += latency_ms
        self.last = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "latency_ms": round(latency_ms, 1),
            "cost_usd": round(self.cost(input_tokens, output_tokens, cache_read, cache_write), 6),
        }
        if cache_read or cache_write:
            self.last.update(cache_read_tokens=cache_read, cache_write_tokens=cache_write)
        return self.last

    def cost(self, input_tokens: Optional[int] = None, output_tokens: Optional[int] = None,
             cache_read: int = 0, cache_write: int = 0) -> float:
        """Cost of the given tokens, or of everything recorded so far when no tokens are given."""
        if input_tokens is None and output_tokens is None:
            i, o = self.input_tokens, self.output_tokens
            cache_read, cache_write = self.cache_read_tokens, self.cache_write_tokens
        else:
            i, o = input_tokens or 0, output_tokens or 0
        priced_input = (i - cache_read - cache_write) + cache_read * CACHE_READ_FACTOR \
            + cache_write * CACHE_WRITE_FACTOR
        return priced_input / 1e6 * self.input_per_m + o / 1e6 * self.output_per_m

    def snapshot(self) -> Dict[str, Any]:
        out = {
            "model": self.model_name,
            "calls": self.calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "latency_ms": round(self.latency_ms, 1),
            "cost_usd": round(self.cost(), 6),
            "cost_is_estimate": True,
        }
        if self.cache_read_tokens or self.cache_write_tokens:
            # What the same tokens would cost without the cache: comparable with runs made without it.
            out.update(cache_read_tokens=self.cache_read_tokens, cache_write_tokens=self.cache_write_tokens,
                       uncached_cost_usd=round(self.cost(self.input_tokens, self.output_tokens), 6))
        return out

    def diff(self, before: Dict[str, Any]) -> Dict[str, Any]:
        """Usage accumulated since an earlier snapshot()."""
        now = self.snapshot()
        out = {"model": now["model"], "cost_is_estimate": True}
        for k in ("calls", "input_tokens", "output_tokens", "total_tokens", "latency_ms", "cost_usd"):
            out[k] = round(now[k] - before.get(k, 0), 6)
        for k in ("cache_read_tokens", "cache_write_tokens", "uncached_cost_usd"):
            if k in now:
                out[k] = round(now[k] - before.get(k, 0), 6)
        return out


def append_usage(working_dir: Path, report: Dict[str, Any]):
    """Append one entry to .waa/usage.json."""
    path = Path(working_dir) / ".waa" / "usage.json"
    entries = []
    if path.exists():
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            entries = []
    entries.append(report)
    path.write_text(json.dumps(entries, indent=2), encoding="utf-8")


class LanguageModel:
    def __init__(self):
        self.usage = Usage()

    def generate(self, messages: List[Dict[str, Any]]) -> str:
        raise NotImplementedError("Subclasses must implement this method")


IMAGE_FORMATS = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif", ".webp": "webp"}


def content_blocks(content: Any) -> List[Dict[str, Any]]:
    """Turn one message's content into Bedrock Converse content blocks.

    A string becomes a single text block (the only form the agent loop uses).
    A list may mix {"text": "..."} and {"image_path": "shot.png"} items, in order;
    each image is read from disk and sent as an image block (vision feature).
    """
    if not isinstance(content, list):
        return [{"text": content}]
    blocks: List[Dict[str, Any]] = []
    for item in content:
        if isinstance(item, str):
            blocks.append({"text": item})
        elif "image_path" in item:
            path = str(item["image_path"])
            fmt = IMAGE_FORMATS.get(os.path.splitext(path)[1].lower())
            if fmt is None:
                raise ValueError(f"Unsupported image type: {path}")
            with open(path, "rb") as f:
                blocks.append({"image": {"format": fmt, "source": {"bytes": f.read()}}})
        elif "text" in item:
            blocks.append({"text": item["text"]})
        else:
            raise ValueError(f"Unknown content item: {sorted(item)}")
    return blocks


def api_content_blocks(content: Any) -> List[Dict[str, Any]]:
    """The same content as content_blocks(), in the Claude API's form (images as base64 blocks).

    The API refuses text blocks that are empty or only whitespace, so those are sent as "(empty)".
    """
    blocks: List[Dict[str, Any]] = []
    for block in content_blocks(content):
        if "image" in block:
            image = block["image"]
            blocks.append({"type": "image", "source": {
                "type": "base64", "media_type": f"image/{image['format']}",
                "data": base64.standard_b64encode(image["source"]["bytes"]).decode("ascii")}})
        else:
            text = block["text"] if isinstance(block["text"], str) else str(block["text"])
            blocks.append({"type": "text", "text": text if text.strip() else "(empty)"})
    return blocks


def count_images(messages: List[Dict[str, Any]]) -> int:
    return sum(1 for m in messages if isinstance(m.get("content"), list)
               for item in m["content"] if isinstance(item, dict) and "image_path" in item)


# Set to 1 to switch prompt caching on for Bedrock calls (run_experiments.py --prompt-cache does it).
BEDROCK_CACHE_ENV = "WAA_BEDROCK_CACHE"


class BedrockLanguageModel(LanguageModel):
    """Bedrock's Converse API.

    Prompt caching is off unless `cache` is true or WAA_BEDROCK_CACHE=1. With it, the last two user turns
    of every request end in a cache point, so a request of a growing conversation reads everything the
    request before it sent from the cache. The model sees the same prompt either way. What changes:
    cached input is billed at about a tenth, and Bedrock does not count cache reads against the tokens
    per minute and tokens per day limits (docs: "How tokens are counted in Amazon Bedrock"). Usage keeps
    the whole prompt in input_tokens and reports the cached parts next to it. A prompt shorter than the
    model's minimum (4,096 tokens for Haiku 4.5) is simply not cached.
    """

    def __init__(self, model_name: str = "us.anthropic.claude-sonnet-4-6", api_key: str = None,
                 pricing: Optional[Dict[str, float]] = None, client=None, cache: Optional[bool] = None):
        super().__init__()
        self.model_name = model_name
        self.temperature = 0.0
        self.max_tokens = 6000
        self.stop_sequences = ["</tool_call>"]   # the agent's tool-call protocol; one-shot mode clears it
        self.usage = Usage(model_name, pricing)
        self._last_latency_ms = 0.0
        self.cache = (os.getenv(BEDROCK_CACHE_ENV, "") == "1") if cache is None else bool(cache)
        if client is not None:              # a ready client (tests): no key, no boto3
            self.client = client
            return

        self.api_key = api_key or os.getenv("AWS_BEARER_TOKEN_BEDROCK")
        if not self.api_key:
            raise ValueError("AWS_BEARER_TOKEN_BEDROCK environment variable not set")

        try:
            import boto3
            from botocore.config import Config
        except ImportError:
            raise ImportError("boto3 package not installed. Install with: pip install boto3")
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = self.api_key
        self.client = boto3.client(
            "bedrock-runtime", region_name="us-east-1", config=Config(connect_timeout=10, read_timeout=180, retries={"max_attempts": 1})
        )

    def generate(self, messages: List[Dict[str, Any]]) -> str:
        system = []
        bedrock_messages = []
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content")
            if role == "system":
                system.append({"text": content})
                continue
            if role == "tool":
                role = "user"
                content = f"Tool result: {content}"
            if role not in ("user", "assistant"):
                continue
            blocks = content_blocks(content)
            if bedrock_messages and bedrock_messages[-1]["role"] == role:
                bedrock_messages[-1]["content"].extend(blocks)
            else:
                bedrock_messages.append({"role": role, "content": blocks})

        # Sonnet requires a user turn after a reasoning-only assistant response.
        if bedrock_messages and bedrock_messages[-1]["role"] == "assistant":
            bedrock_messages.append({"role": "user", "content": [{"text":
                "Continue."
            }]})

        if self.cache:
            # One point where the request before this one ended, one at the end of this one.
            for m in [m for m in bedrock_messages if m["role"] == "user"][-2:]:
                m["content"].append({"cachePoint": {"type": "default"}})

        try:
            request = {
                "modelId": self.model_name,
                "messages": bedrock_messages,
                "inferenceConfig": {
                    "temperature": self.temperature,
                    "maxTokens": self.max_tokens,
                },
            }
            if system:
                request["system"] = system
            if self.stop_sequences:
                request["inferenceConfig"]["stopSequences"] = list(self.stop_sequences)
            response = self._converse_with_backoff(request)
            u = response.get("usage", {}) or {}
            # Converse reports cached tokens apart from inputTokens; Usage wants the whole prompt.
            cache_read = int(u.get("cacheReadInputTokens", 0) or 0)
            cache_write = int(u.get("cacheWriteInputTokens", 0) or 0)
            self.usage.record(
                int(u.get("inputTokens", 0)) + cache_read + cache_write,
                int(u.get("outputTokens", 0)),
                float(response.get("metrics", {}).get("latencyMs", self._last_latency_ms)),
                cache_read=cache_read, cache_write=cache_write,
            )
            text = "".join(
                block["text"] for block in response["output"]["message"]["content"]
                if "text" in block
            )
            # Generation stops at the closing tag (stop sequence), so put it back.
            if response.get("stopReason") == "stop_sequence" and "<tool_call>" in text:
                text += "</tool_call>"
            return text
        except Exception as e:
            raise RuntimeError(f"Bedrock API error: {str(e)}")

    # Throttling (per-minute limits) is common when several roles run back to back.
    # Retry with exponential backoff; a daily-quota message is not retried.
    MAX_RETRIES = 6
    BASE_DELAY_S = 5.0

    def _converse_with_backoff(self, request):
        delay = self.BASE_DELAY_S
        for attempt in range(self.MAX_RETRIES + 1):
            t0 = time.time()
            try:
                resp = self.client.converse(**request)
                self._last_latency_ms = (time.time() - t0) * 1000
                return resp
            except Exception as e:  # botocore ClientError and friends
                msg = str(e)
                code = getattr(e, "response", {}).get("Error", {}).get("Code", "") if hasattr(e, "response") else ""
                retryable = code in ("ThrottlingException", "TooManyRequestsException", "ServiceUnavailableException",
                                     "ModelNotReadyException", "InternalServerException") or "Throttling" in msg \
                    or "Could not connect" in msg or "Read timeout" in msg or "Connection" in type(e).__name__
                if "per day" in msg or not retryable or attempt == self.MAX_RETRIES:
                    raise
                time.sleep(delay)
                delay = min(delay * 2, 120.0)


# Bedrock model ids and the Claude API ids of the same models.
API_MODEL_IDS = {
    "us.anthropic.claude-haiku-4-5-20251001-v1:0": "claude-haiku-4-5",
    "us.anthropic.claude-haiku-4-5": "claude-haiku-4-5",
    "us.anthropic.claude-sonnet-4-6": "claude-sonnet-4-6",
}
API_KEY_ENV = "WAA_ANTHROPIC_API_KEY"


def api_model_id(name: str) -> str:
    """The Claude API id of a model given by its Bedrock id; any other name is returned as it is."""
    if name in API_MODEL_IDS:
        return API_MODEL_IDS[name]
    m = re.fullmatch(r"(?:[a-z]{2,4}\.)?anthropic\.(claude-[a-z0-9-]+?)(?:-\d{8})?(?:-v\d+:\d+)?", name or "")
    return m.group(1) if m else name


class AnthropicLanguageModel(LanguageModel):
    """The Claude API (api.anthropic.com) through the official SDK, for runs that do not use Bedrock.

    It behaves like BedrockLanguageModel: the same model (Bedrock ids are mapped to API ids), temperature 0,
    the same stop sequence, max_tokens and message shaping, so runs on either backend can be compared.

    - The key comes from WAA_ANTHROPIC_API_KEY, never from ANTHROPIC_API_KEY: Claude Code running in the
      same shell would pick that one up and spend it.
    - The SDK is kept below 2.0. Release 2.x sends API version 2026-10-21, which refuses `temperature`;
      1.x sends 2023-06-01, where temperature 0 is still accepted. 1.x no longer has a typed `temperature`
      argument, so it goes in extra_body.
    - Prompt caching: the last block of each request carries a cache marker, so the next request of the
      same conversation reads everything before it from the cache. That changes the bill (cached input
      costs about a tenth) and keeps cached tokens out of the input-tokens-per-minute limit; it does not
      change what the model sees. Usage keeps the whole prompt in input_tokens and the cached parts
      apart, so token counts stay comparable with Bedrock runs.
    - Rate-limit (429) and overload errors are retried by the SDK, with its own backoff.
    """
    MAX_RETRIES = 8
    TIMEOUT_S = 300.0

    def __init__(self, model_name: str = "us.anthropic.claude-sonnet-4-6", api_key: str = None,
                 pricing: Optional[Dict[str, float]] = None, client=None, cache: bool = True):
        super().__init__()
        self.model_name = api_model_id(model_name)
        self.temperature = 0.0
        self.max_tokens = 6000
        self.cache = cache
        self.usage = Usage(self.model_name, pricing)
        if client is None:
            key = api_key or os.getenv(API_KEY_ENV)
            if not key:
                raise ValueError(f"{API_KEY_ENV} environment variable not set")
            try:
                import anthropic
            except ImportError:
                raise ImportError("anthropic package not installed. Install with: pip install 'anthropic>=1.17,<2'")
            client = anthropic.Anthropic(api_key=key, max_retries=self.MAX_RETRIES, timeout=self.TIMEOUT_S)
        self.client = client

    def request(self, messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """The keyword arguments of messages.create() for these messages."""
        system: List[Dict[str, Any]] = []
        api_messages: List[Dict[str, Any]] = []
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content")
            if role == "system":
                system.append({"type": "text", "text": content if isinstance(content, str) else str(content)})
                continue
            if role == "tool":
                role = "user"
                content = f"Tool result: {content}"
            if role not in ("user", "assistant"):
                continue
            blocks = api_content_blocks(content)
            if api_messages and api_messages[-1]["role"] == role:
                api_messages[-1]["content"].extend(blocks)
            else:
                api_messages.append({"role": role, "content": blocks})
        # As on Bedrock: a conversation that ends with the model's turn gets a user turn after it.
        if api_messages and api_messages[-1]["role"] == "assistant":
            api_messages.append({"role": "user", "content": [{"type": "text", "text": "Continue."}]})
        if self.cache and api_messages:
            last = api_messages[-1]["content"]
            last[-1] = {**last[-1], "cache_control": {"type": "ephemeral"}}
        request: Dict[str, Any] = {
            "model": self.model_name,
            "max_tokens": self.max_tokens,
            "messages": api_messages,
            "stop_sequences": ["</tool_call>"],
            "extra_body": {"temperature": self.temperature},
        }
        if system:
            request["system"] = system
        return request

    def generate(self, messages: List[Dict[str, Any]]) -> str:
        request = self.request(messages)
        t0 = time.time()
        try:
            response = self.client.messages.create(**request)
        except Exception as e:
            raise RuntimeError(f"Claude API error: {e}")
        u = response.usage
        cache_read = int(getattr(u, "cache_read_input_tokens", 0) or 0)
        cache_write = int(getattr(u, "cache_creation_input_tokens", 0) or 0)
        self.usage.record(int(u.input_tokens or 0) + cache_read + cache_write, int(u.output_tokens or 0),
                          (time.time() - t0) * 1000, cache_read=cache_read, cache_write=cache_write)
        text = "".join(block.text for block in response.content if getattr(block, "type", "") == "text")
        # Generation stops at the closing tag (stop sequence), so put it back.
        if response.stop_reason == "stop_sequence" and "<tool_call>" in text:
            text += "</tool_call>"
        return text


class MockLanguageModel(LanguageModel):
    def __init__(self, responses: List[str] = None):
        super().__init__()
        self.responses = responses or [
            '<tool_call>{"tool": "fs.read", "arguments": {"path": "package.json"}}</tool_call>',
            'Let me check the project structure.',
            '<tool_call>{"tool": "tests.run", "arguments": {"type": "all"}}</tool_call>',
            '<terminate>'
        ]
        self.call_count = 0
        self.images_received = 0          # image items seen across all calls (vision tests)
        self.usage = Usage("mock")

    def generate(self, messages: List[Dict[str, Any]]) -> str:
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        self.images_received += count_images(messages)
        # Rough estimate (4 chars per token) so the accounting path is exercised in tests.
        prompt_chars = sum(len(str(m.get("content", ""))) for m in messages)
        self.usage.record(prompt_chars // 4, len(response) // 4, 0.0)
        return response

    def reset(self):
        self.call_count = 0


def create_language_model(config: Dict[str, Any]) -> LanguageModel:
    llm_type = config.get("llm_type", "mock")

    if llm_type == "bedrock":
        model_name = config.get("model", "us.anthropic.claude-sonnet-4-6")
        api_key = config.get("api_key", os.getenv("AWS_BEARER_TOKEN_BEDROCK"))
        return BedrockLanguageModel(model_name=model_name, api_key=api_key, pricing=config.get("pricing"))
    elif llm_type == "anthropic":
        return AnthropicLanguageModel(model_name=config.get("model", "us.anthropic.claude-sonnet-4-6"),
                                      pricing=config.get("pricing"))
    elif llm_type == "mock":
        responses = config.get("mock_responses")
        return MockLanguageModel(responses=responses)
    else:
        raise ValueError(f"Unknown llm_type: {llm_type}. Use 'bedrock', 'anthropic' or 'mock'.")
