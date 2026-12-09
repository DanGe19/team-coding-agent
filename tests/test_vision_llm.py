"""Vision, part 1: the LLM client accepts images next to text (no API calls)."""
import os, shutil, struct, sys, tempfile, unittest, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from waa.llm import BedrockLanguageModel, MockLanguageModel, content_blocks


def tiny_png(path: Path, rgb=(255, 0, 0)) -> bytes:
    """Write a valid 1x1 PNG and return its bytes."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"\x00" + bytes(rgb)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    path.write_bytes(png)
    return png


class FakeBedrockClient:
    def __init__(self):
        self.requests = []

    def converse(self, **request):
        self.requests.append(request)
        return {"output": {"message": {"content": [{"text": "a red square"}]}},
                "usage": {"inputTokens": 12, "outputTokens": 3}, "metrics": {"latencyMs": 5},
                "stopReason": "end_turn"}


class TestImageMessages(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="test_vision_llm_"))
        self.png = self.dir / "shot.png"
        self.png_bytes = tiny_png(self.png)
        self._key = os.environ.get("AWS_BEARER_TOKEN_BEDROCK")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        if self._key is None:
            os.environ.pop("AWS_BEARER_TOKEN_BEDROCK", None)
        else:
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = self._key

    def test_string_content_is_unchanged(self):
        self.assertEqual(content_blocks("hello"), [{"text": "hello"}])

    def test_list_content_becomes_text_and_image_blocks(self):
        blocks = content_blocks([{"text": "before"}, {"image_path": str(self.png)}, {"text": "after"}])
        self.assertEqual(blocks[0], {"text": "before"})
        self.assertEqual(blocks[1], {"image": {"format": "png", "source": {"bytes": self.png_bytes}}})
        self.assertEqual(blocks[2], {"text": "after"})

    def test_jpeg_suffix_and_bad_items(self):
        jpg = self.dir / "shot.JPG"
        jpg.write_bytes(b"not really a jpeg")
        self.assertEqual(content_blocks([{"image_path": jpg}])[0]["image"]["format"], "jpeg")
        with self.assertRaises(ValueError):
            content_blocks([{"image_path": str(self.dir / "shot.bmp")}])
        with self.assertRaises(ValueError):
            content_blocks([{"video": "x"}])

    def test_bedrock_request_carries_the_image(self):
        llm = BedrockLanguageModel(model_name="us.anthropic.claude-haiku-4-5-20251001-v1:0", api_key="test-key")
        llm.client = FakeBedrockClient()
        text = llm.generate([
            {"role": "system", "content": "You review screenshots."},
            {"role": "user", "content": "Plain text turn."},
            {"role": "assistant", "content": "ok"},
            {"role": "user", "content": [{"text": "What is in this picture?"}, {"image_path": str(self.png)}]},
            {"role": "user", "content": "Answer in three words."},
        ])
        self.assertEqual(text, "a red square")
        request = llm.client.requests[0]
        self.assertEqual(request["system"], [{"text": "You review screenshots."}])
        messages = request["messages"]
        self.assertEqual([m["role"] for m in messages], ["user", "assistant", "user"])
        self.assertEqual(messages[0]["content"], [{"text": "Plain text turn."}])        # string path as before
        self.assertEqual(messages[2]["content"], [                                      # two user turns merged
            {"text": "What is in this picture?"},
            {"image": {"format": "png", "source": {"bytes": self.png_bytes}}},
            {"text": "Answer in three words."},
        ])
        self.assertEqual(llm.usage.input_tokens, 12)

    def test_mock_records_images(self):
        mock = MockLanguageModel(responses=["fine"])
        mock.generate([{"role": "user", "content": "no image here"}])
        self.assertEqual(mock.images_received, 0)
        mock.generate([{"role": "user", "content": [{"text": "look"}, {"image_path": str(self.png)},
                                                     {"image_path": str(self.png)}]}])
        self.assertEqual(mock.images_received, 2)
        self.assertEqual(mock.call_count, 2)


if __name__ == "__main__":
    unittest.main()
