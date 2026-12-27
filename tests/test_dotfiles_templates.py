"""Offline validation for important chezmoi templates."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHEZMOI = shutil.which("chezmoi")


@unittest.skipUnless(CHEZMOI, "chezmoi is required to render dotfiles templates")
class DotfilesTemplateTests(unittest.TestCase):
    """Render templates through chezmoi and validate their data formats."""

    def render(self, relative_path: str) -> str:
        """Render a repository template with the checked-in source context."""
        result = subprocess.run(
            [
                CHEZMOI,
                "execute-template",
                "--source",
                "dotfiles",
                "-f",
                str(pathlib.Path("dotfiles") / relative_path),
            ],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout

    def test_magpie_template_is_valid_toml(self) -> None:
        data = tomllib.loads(
            self.render("dot_config/mise/conf.d/magpie.toml.tmpl")
        )
        tool = data["tools"]["github:yetone/magpie"]
        self.assertEqual(tool["version"], "latest")
        self.assertEqual(tool["rename_exe"], "magpie")
        self.assertIn("asset_pattern", tool)

    def test_orca_template_is_valid_toml(self) -> None:
        data = tomllib.loads(self.render("dot_config/mise/conf.d/orca.toml.tmpl"))
        self.assertTrue(
            "tools" in data or "bootstrap" in data,
            "Orca template must define a platform-specific tool/package",
        )
        if "tools" in data:
            tool = data["tools"]["github:stablyai/orca"]
            self.assertEqual(tool["version"], "latest")
            self.assertEqual(tool["rename_exe"], "orca-ide")
            self.assertIn("asset_pattern", tool)
        else:
            self.assertIn("brew-cask:stablyai/orca/orca", data["bootstrap"]["packages"])

    def test_chezmoi_age_config_has_recipients_and_identity(self) -> None:
        rendered = self.render("dot_config/chezmoi/chezmoi.yaml.tmpl")
        self.assertIn('encryption: "age"', rendered)
        self.assertRegex(rendered, r"(?m)^  recipients:\s*$")
        self.assertRegex(rendered, r"(?m)^  identities:\s*$")
        self.assertIn("age1", rendered)
        self.assertIn("~/.config/chezmoi/key.txt", rendered)


class MiseConfHashTests(unittest.TestCase):
    """Ensure mise conf.d templates participate in package-change hashing."""

    def test_conf_templates_are_included_in_change_trigger_hashes(self) -> None:
        trigger = (
            ROOT
            / "dotfiles"
            / ".chezmoiscripts"
            / "run_onchange_after_install-packages.sh.tmpl"
        ).read_text(encoding="utf-8")
        templates = sorted(
            (ROOT / "dotfiles" / "dot_config" / "mise" / "conf.d").glob(
                "*.tmpl"
            )
        )

        self.assertTrue(templates, "expected mise conf.d templates")
        for template in templates:
            include = f'dot_config/mise/conf.d/{template.name}'
            with self.subTest(template=template.name):
                self.assertRegex(
                    trigger,
                    rf'(?m)^.*include "{re.escape(include)}" \| sha256sum.*$',
                )


if __name__ == "__main__":
    unittest.main()
