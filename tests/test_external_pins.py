"""Offline contract tests for pinned chezmoi external assets."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "dotfiles/.chezmoidata.toml"
EXTERNAL_TEMPLATE = ROOT / "dotfiles/.chezmoiexternal.toml.tmpl"
CHEZMOI = shutil.which("chezmoi")


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render dotfiles templates")
class ExternalPinTests(unittest.TestCase):
    """Ensure all pinned checksums reach the rendered installer script."""

    def test_pins_render_offline_into_installer_script(self) -> None:
        data = tomllib.loads(DATA.read_text(encoding="utf-8"))
        checksums: list[str] = []
        for name, config in data["externals"].items():
            if name == "monaspace":
                checksums.append(config["sha256"])
                continue
            for os_config in config.values():
                if not isinstance(os_config, dict):
                    continue
                for platform_config in os_config.values():
                    if isinstance(platform_config, dict) and "sha256" in platform_config:
                        checksums.append(platform_config["sha256"])

        result = subprocess.run(
            [
                CHEZMOI,
                "execute-template",
                "--source",
                "dotfiles",
                "-f",
                "dotfiles/.chezmoiscripts/run_onchange_after_install-externals.sh.tmpl",
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        rendered = result.stdout
        self.assertTrue(rendered.startswith("#!/usr/bin/env bash"))
        self.assertFalse(EXTERNAL_TEMPLATE.exists())
        self.assertNotRegex(rendered, r"(?i)(latest|/master(?:[./?#]|$))")
        for checksum in checksums:
            with self.subTest(checksum=checksum):
                self.assertRegex(checksum, r"^[0-9a-f]{64}$")
                self.assertIn(checksum, rendered)


if __name__ == "__main__":
    unittest.main()
