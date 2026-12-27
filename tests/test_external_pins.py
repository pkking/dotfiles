"""Offline contract tests for pinned chezmoi external assets."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "dotfiles/.chezmoiexternal.toml.tmpl"
CHEZMOI = shutil.which("chezmoi")
EXPECTED_PATHS = {
    ".local/bin/mise": "mise/bin/mise",
    ".oh-my-zsh": None,
    ".local/share/fonts": "monaspace",
    ".local/bin/skillshare": "skillshare",
    ".local/bin/lazyssh": "lazyssh",
    ".local/bin/yazi": None,
    ".local/bin/zellij": "zellij",
}


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render dotfiles templates")
class ExternalPinTests(unittest.TestCase):
    """Ensure external URLs and checksums render without dynamic lookups."""

    def test_pins_render_offline_as_valid_toml(self) -> None:
        source = TEMPLATE.read_text(encoding="utf-8")
        self.assertNotIn("gitHubLatestRelease", source)
        result = subprocess.run(
            [
                CHEZMOI,
                "execute-template",
                "--source",
                "dotfiles",
                "-f",
                "dotfiles/.chezmoiexternal.toml.tmpl",
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        data = tomllib.loads(result.stdout)
        self.assertEqual(set(data), set(EXPECTED_PATHS))
        for target, expected_path in EXPECTED_PATHS.items():
            with self.subTest(target=target):
                entry = data[target]
                self.assertEqual(entry["type"], "archive" if target in {".oh-my-zsh", ".local/share/fonts"} else "archive-file")
                self.assertRegex(entry["checksum"]["sha256"], r"^[0-9a-f]{64}$")
                url = entry["url"]
                self.assertNotRegex(url, r"(?i)(latest|/master(?:\.tar\.gz)?(?:$|[?#]))")
                if expected_path is not None:
                    self.assertEqual(entry["path"], expected_path)
                if target == ".oh-my-zsh":
                    self.assertRegex(url, r"/archive/[0-9a-f]{40}\.tar\.gz$")
                    self.assertEqual(entry["stripComponents"], 1)


if __name__ == "__main__":
    unittest.main()
