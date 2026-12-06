import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import tools


class WorkspaceToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.patcher = patch.object(tools, "WORKSPACE", self.root)
        self.patcher.start()
        (self.root / "notes.md").write_text("Decision: use local-first execution.\nOpen item: add durable queue.\n", encoding="utf-8")
        (self.root / "secret.bin").write_bytes(b"not readable")

    def tearDown(self):
        self.patcher.stop()
        self.temp.cleanup()

    def test_list_workspace_files_only_allowed_types(self):
        self.assertEqual(tools.list_workspace_files(), ["notes.md"])

    def test_read_workspace_file(self):
        self.assertIn("local-first", tools.read_workspace_file("notes.md"))

    def test_reject_path_traversal(self):
        with self.assertRaises(ValueError):
            tools.resolve_workspace_path("../outside.txt")

    def test_reject_disallowed_extension(self):
        with self.assertRaises(ValueError):
            tools.read_workspace_file("secret.bin")

    def test_reject_unknown_tool(self):
        with self.assertRaises(ValueError):
            tools.execute_tool("delete_file", {})

    def test_reject_non_object_arguments(self):
        with self.assertRaises(ValueError):
            tools.execute_tool("list_workspace_files", "limit=10")

    def test_reject_extra_argument_fields(self):
        with self.assertRaises(ValueError):
            tools.execute_tool("list_workspace_files", {"limit": 10, "path": "../outside"})

    def test_reject_boolean_limit(self):
        with self.assertRaises(ValueError):
            tools.execute_tool("list_workspace_files", {"limit": True})

    def test_reject_oversized_search_query(self):
        with self.assertRaises(ValueError):
            tools.execute_tool("search_workspace", {"query": "x" * 501})

    def test_symlink_to_external_file_is_not_listed_or_readable(self):
        outside = self.root.parent / (self.root.name + "-outside.txt")
        outside.write_text("external secret", encoding="utf-8")
        link = self.root / "linked.txt"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("Symlink creation is not permitted on this platform")
        self.assertNotIn("linked.txt", tools.list_workspace_files())
        with self.assertRaises(ValueError):
            tools.read_workspace_file("linked.txt")
        outside.unlink()

    def test_search_workspace_returns_line_reference(self):
        matches = tools.search_workspace("durable queue")
        self.assertEqual(matches[0]["path"], "notes.md")
        self.assertEqual(matches[0]["line"], 2)


if __name__ == "__main__":
    unittest.main()
