"""Offline contract tests for nested Python bytecode ignore patterns."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE_IGNORE = ROOT / "dotfiles/.chezmoiignore"
ROOT_IGNORE = ROOT / ".chezmoiignore"


class ChezmoiIgnorePycacheTests(unittest.TestCase):
    """Ensure nested bytecode is ignored from the active source directory."""

    def test_patterns_live_in_dotfiles_source_and_match_nested_paths(self):
        self.assertTrue(SOURCE_IGNORE.is_file())
        self.assertFalse(ROOT_IGNORE.exists(), "old root ignore file must stay absent")

        lines = SOURCE_IGNORE.read_text(encoding="utf-8").splitlines()
        self.assertIn("**/__pycache__", lines)
        self.assertIn("**/*.pyc", lines)
        self.assertNotIn("__pycache__", lines)
        self.assertNotIn("*.pyc", lines)


if __name__ == "__main__":
    unittest.main()
