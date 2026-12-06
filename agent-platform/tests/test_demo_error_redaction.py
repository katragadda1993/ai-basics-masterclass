import unittest
from unittest.mock import patch

from app import demo


class DemoErrorRedactionTests(unittest.IsolatedAsyncioTestCase):
    async def test_demo_exception_is_not_persisted_or_streamed(self):
        secret = "DEMO_SECRET_SENTINEL"
        with patch.object(demo.db, "update_task") as update_task, \
             patch.object(demo.db, "add_event") as add_event, \
             patch.object(demo.db, "cancellation_requested", return_value=False), \
             patch.object(demo.db, "start_step", side_effect=RuntimeError(
                 f"write failed https://internal.example/?token={secret}"
             )):
            await demo.run_demo_task("demo-redaction", "workspace_research", "Inspect these documents")

        visible = str(update_task.call_args_list) + str(add_event.call_args_list)
        self.assertNotIn(secret, visible)
        self.assertNotIn("internal.example", visible)
        self.assertIn("Offline workflow failed", visible)


if __name__ == "__main__":
    unittest.main()
