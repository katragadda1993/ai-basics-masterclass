import unittest

from app.workflows import parse_tool_arguments


class ModelToolArgumentParsingTests(unittest.TestCase):
    def test_parses_json_object(self):
        self.assertEqual(parse_tool_arguments('{"path":"notes.md"}'), {"path": "notes.md"})

    def test_rejects_malformed_json_instead_of_defaulting(self):
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            parse_tool_arguments('{"limit":')

    def test_rejects_json_array(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            parse_tool_arguments('["notes.md"]')

    def test_rejects_json_scalar(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            parse_tool_arguments('"list everything"')

    def test_rejects_missing_arguments(self):
        with self.assertRaisesRegex(ValueError, "JSON object"):
            parse_tool_arguments(None)

    def test_accepts_already_decoded_object(self):
        self.assertEqual(parse_tool_arguments({"limit": 5}), {"limit": 5})


if __name__ == "__main__":
    unittest.main()
