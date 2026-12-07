import unittest

from app.workflows import validate_tool_call_batch, validate_tool_call_budget


class ToolCallBudgetTests(unittest.TestCase):
    def test_accepts_batch_at_limit(self):
        calls = [{"id": str(i), "function": {"name": "list_files"}} for i in range(4)]
        self.assertEqual(validate_tool_call_batch(calls, limit=4), calls)

    def test_rejects_oversized_batch_before_dispatch(self):
        calls = [{"id": str(i)} for i in range(5)]
        with self.assertRaisesRegex(ValueError, "per-response limit is 4"):
            validate_tool_call_batch(calls, limit=4)

    def test_task_budget_allows_remaining_capacity(self):
        calls = [{"id": "1"}, {"id": "2"}]
        self.assertEqual(validate_tool_call_budget(3, calls, limit=5), calls)

    def test_task_budget_rejects_before_dispatch(self):
        with self.assertRaisesRegex(ValueError, "Task tool-call budget exceeded"):
            validate_tool_call_budget(4, [{"id": "1"}, {"id": "2"}], limit=5)

    def test_task_budget_rejects_invalid_counter(self):
        with self.assertRaisesRegex(ValueError, "non-negative integer"):
            validate_tool_call_budget(True, [], limit=5)

    def test_rejects_non_list_payload(self):
        with self.assertRaisesRegex(ValueError, "must be a list"):
            validate_tool_call_batch({"name": "read_file"}, limit=4)

    def test_rejects_non_object_call(self):
        with self.assertRaisesRegex(ValueError, "must be an object"):
            validate_tool_call_batch([{"id": "1"}, "not-an-object"], limit=4)


if __name__ == "__main__":
    unittest.main()
