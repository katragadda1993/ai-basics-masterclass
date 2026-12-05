import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.demo import build_demo_report


class OfflineDemoTests(unittest.TestCase):
    def test_report_includes_file_evidence_and_limitations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "brief.md").write_text("Decision: keep the process simple.\n", encoding="utf-8")
            with patch("app.tools.WORKSPACE", root):
                report = build_demo_report("workspace_research", "Summarize the workspace")
        self.assertIn("brief.md", report)
        self.assertIn("keep the process simple", report)
        self.assertIn("no language model", report)

    def test_empty_workspace_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("app.tools.WORKSPACE", Path(directory)):
                report = build_demo_report("workspace_research", "Find project notes")
        self.assertIn("No readable files found", report)

    def test_document_mode_is_labeled_preview(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("app.tools.WORKSPACE", Path(directory)):
                report = build_demo_report("document_draft", "Draft a status note")
        self.assertIn("Draft preview (offline demo)", report)
        self.assertIn("Replace this preview", report)


if __name__ == "__main__":
    unittest.main()
