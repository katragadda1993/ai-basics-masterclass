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

    def test_search_workspace_returns_line_reference(self):
        matches = tools.search_workspace("durable queue")
        self.assertEqual(matches[0]["path"], "notes.md")
        self.assertEqual(matches[0]["line"], 2)


if __name__ == "__main__":
    unittest.main()
