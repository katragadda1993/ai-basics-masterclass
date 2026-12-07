import json
import unittest

from app.workflows import serialize_tool_result


class ToolOutputBudgetTests(unittest.TestCase):
    def test_small_result_is_preserved(self):
        source = {"files": ["a.txt", "b.txt"]}
        self.assertEqual(json.loads(serialize_tool_result(source, 512)), source)

    def test_large_result_is_valid_json_and_marked_truncated(self):
        encoded = serialize_tool_result({"content": "x" * 10000}, 512)
        self.assertLessEqual(len(encoded.encode("utf-8")), 512)
        result = json.loads(encoded)
        self.assertTrue(result["truncated"])
        self.assertGreater(result["original_bytes"], 512)
        self.assertIsInstance(result["preview"], str)

    def test_multibyte_content_respects_utf8_byte_limit(self):
        encoded = serialize_tool_result({"content": "雪🙂" * 5000}, 384)
        self.assertLessEqual(len(encoded.encode("utf-8")), 384)
        self.assertTrue(json.loads(encoded)["truncated"])

    def test_invalid_small_limit_uses_safe_minimum(self):
        encoded = serialize_tool_result({"content": "x" * 1000}, 1)
        self.assertLessEqual(len(encoded.encode("utf-8")), 256)
        self.assertTrue(json.loads(encoded)["truncated"])


if __name__ == "__main__":
    unittest.main()
