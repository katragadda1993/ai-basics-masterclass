import unittest

from app.workflows import validate_tool_call_batch


class ToolCallBudgetTests(unittest.TestCase):
    def test_accepts_batch_at_limit(self):
        calls = [{"id": str(i), "function": {"name": "list_files"}} for i in range(4)]
        self.assertEqual(validate_tool_call_batch(calls, limit=4), calls)

    def test_rejects_oversized_batch_before_dispatch(self):
        calls = [{"id": str(i)} for i in range(5)]
        with self.assertRaisesRegex(ValueError, "per-response limit is 4"):
            validate_tool_call_batch(calls, limit=4)

    def test_rejects_non_list_payload(self):
        with self.assertRaisesRegex(ValueError, "must be a list"):
            validate_tool_call_batch({"name": "read_file"}, limit=4)

    def test_rejects_non_object_call(self):
        with self.assertRaisesRegex(ValueError, "must be an object"):
            validate_tool_call_batch([{"id": "1"}, "not-an-object"], limit=4)


if __name__ == "__main__":
    unittest.main()
