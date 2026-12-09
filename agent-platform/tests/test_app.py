import os, tempfile, unittest
from pathlib import Path

class StarterContractTests(unittest.TestCase):
    def test_source_has_bounded_request_and_demo_only_adapter(self):
        source = (Path(__file__).parents[1] / "app.py").read_text()
        self.assertIn("16384", source)
        self.assertIn("DEMO", source)
        self.assertIn("BEGIN", source) if "BEGIN" in source else self.assertIn("with connect()", source)
        self.assertIn("No network access", source)

if __name__ == "__main__":
    unittest.main()
