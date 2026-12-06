import unittest
from unittest.mock import AsyncMock, patch

from app import workflows


class WorkflowErrorRedactionTests(unittest.IsolatedAsyncioTestCase):
    async def test_internal_exception_is_not_persisted_or_streamed(self):
        secret = "DO_NOT_LEAK"
        with patch.object(workflows.db, "update_task") as update_task, \
             patch.object(workflows.db, "add_event") as add_event, \
             patch.object(workflows.db, "cancellation_requested", return_value=False), \
             patch.object(workflows, "OpenAICompatibleLocalProvider") as provider_type:
            provider_type.return_value.chat = AsyncMock(
                side_effect=RuntimeError(f"request failed https://internal.example/?token={secret}")
            )
            await workflows.run_task("task-redaction", "workspace_research", "Research this workspace", "test-model")

        persisted = str(update_task.call_args_list) + str(add_event.call_args_list)
        self.assertNotIn(secret, persisted)
        self.assertNotIn("internal.example", persisted)
        self.assertIn("Workflow failed", persisted)


if __name__ == "__main__":
    unittest.main()
