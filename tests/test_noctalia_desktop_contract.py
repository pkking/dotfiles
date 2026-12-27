"""Offline contract checks for the managed Noctalia desktop config."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "dotfiles/dot_config/noctalia/desktop.toml.tmpl"
NIRI_TEMPLATE = ROOT / "dotfiles/dot_config/noctalia/templates/niri-colors.kdl"


class NoctaliaDesktopContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chezmoi = shutil.which("chezmoi")
        template = TEMPLATE.read_text(encoding="utf-8")
        if cls.chezmoi is None:
            # The managed template currently uses only homeDir interpolation.
            # In lightweight CI, validate that exact static contract rather
            # than silently skipping every Noctalia test.
            marker = "{{ .chezmoi.homeDir }}"
            if template.count("{{") != template.count(marker) or template.count("}}") != template.count(marker):
                raise AssertionError("unrecognized chezmoi template expression")
            cls.rendered_text = template.replace(marker, str(Path.home()))
        else:
            rendered = subprocess.run(
                [cls.chezmoi, "execute-template", "--init=false"],
                input=template.encode("utf-8"),
                cwd=ROOT,
                check=True,
                capture_output=True,
            ).stdout
            cls.rendered_text = rendered.decode("utf-8")
        cls.config = tomllib.loads(cls.rendered_text)

    def test_wallpaper_scheduler_is_explicitly_opt_in_and_disabled_here(self) -> None:
        self.assertEqual(self.config["wallpaper"]["automation"]["enabled"], False)
        asset_guidance = (ROOT / "docs/mocha-wallpaper-assets.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Native Noctalia wallpaper automation stays disabled", asset_guidance)
        self.assertIn("sole opt-in ezwallpaper", asset_guidance)
        self.assertNotIn("users may explicitly\nset its managed `enabled` flag to true", asset_guidance)
        transitions = ["fade", "wipe", "disc", "stripes", "zoom", "honeycomb"]
        self.assertEqual(self.config["wallpaper"]["transition"], transitions)
        self.assertEqual(self.config["lockscreen"]["transition"], ["fade"])
        self.assertTrue(self.config["wallpaper"]["per_monitor_directories"])

    def test_builtin_theme_import_is_preserved(self) -> None:
        templates = self.config["theme"]["templates"]
        self.assertTrue(templates["enable_builtin_templates"])
        self.assertEqual(templates["builtin_ids"], ["alacritty", "gtk3", "gtk4"])

    def test_verified_lock_screen_widgets_and_exclusions(self) -> None:
        widgets = self.config["lockscreen_widgets"]["widget"]
        self.assertIn("main-clock", widgets)
        self.assertIn("portrait-clock", widgets)
        self.assertTrue(any(widget["type"] == "login_box" for widget in widgets.values()))
        self.assertIn("plugins", self.config)
        self.assertNotIn("location", self.config.get("weather", {}))
        self.assertNotIn("Shanghai", self.rendered_text)

    def test_template_paths_render_without_unexpanded_chezmoi_markers(self) -> None:
        self.assertNotIn("{{", self.rendered_text)
        self.assertNotIn("}}", self.rendered_text)
        self.assertIn(str(Path.home()), self.rendered_text)

    @unittest.skipUnless(shutil.which("noctalia"), "Noctalia validator is not installed")
    def test_installed_noctalia_validator_accepts_rendered_config(self) -> None:
        version = subprocess.run(
            ["noctalia", "--version"], check=True, capture_output=True, text=True
        ).stdout.strip()
        match = re.search(r"(?:v)?(\d+)\.(\d+)\.(\d+)", version)
        if match is None:
            self.skipTest(f"could not parse Noctalia version {version!r}")
        self.assertGreaterEqual((int(match.group(1)), int(match.group(2))), (5, 6))
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "desktop.toml"
            path.write_text(self.rendered_text, encoding="utf-8")
            subprocess.run(
                ["noctalia", "config", "validate", str(path)],
                check=True,
                capture_output=True,
                text=True,
            )

    def test_niri_template_contract(self) -> None:
        user_template = self.config["theme"]["templates"]["user"]["niri"]
        self.assertEqual(user_template["input_path"], "templates/niri-colors.kdl")
        self.assertEqual(user_template["output_path"], "$XDG_CONFIG_HOME/niri/colors.kdl")
        shell = self.config["shell"]
        self.assertTrue(shell["niri_overview_type_to_launch_enabled"])
        self.assertTrue(shell["niri_overview_close_on_launch_enabled"])
        self.assertTrue(shell["launch_apps_as_systemd_services"])
        hooks = self.config["hooks"]
        for name in (
            "session_locked", "session_unlocked", "wallpaper_changed",
            "theme_mode_changed", "logging_out", "rebooting", "shutting_down",
        ):
            self.assertIn(name, hooks)
            self.assertTrue(all("|| true" in command for command in hooks[name]))
        self.assertEqual(
            self.config["nightlight"],
            {"enabled": False, "temperature_day": 6500, "temperature_night": 3800},
        )

        template = NIRI_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn(
            "Rendered by Noctalia from the active palette; do not edit by hand.",
            template,
        )
        # In Noctalia 5.6, set_alpha on a .hex expression silently loses alpha;
        # rgba keeps the alpha channel when the palette value is re-serialized.
        self.assertNotRegex(template, r"\{\{[^}]*\.hex\s*\|\s*set_alpha\b[^}]*\}\}")
        shadow_line = next(line for line in template.splitlines() if 'color "{{ colors.shadow.' in line)
        self.assertRegex(
            shadow_line,
            r"\.rgba\s*\|\s*set_alpha\s+0\.44|\.hsla\s*\|\s*set_alpha\s+0\.44|\.hex\s*\}\}\"\s*#[0-9a-fA-F]{2}",
        )
        values = {
            "colors.primary.default.hex": "#112233",
            "colors.outline_variant.default.hex": "#223344",
            "colors.tertiary.default.hex": "#334455",
            "colors.outline.default.hex": "#445566",
            "colors.error.default.hex": "#556677",
            "colors.shadow.default.rgba | set_alpha 0.44": "rgba(102, 119, 136, 0.44)",
        }
        rendered = template
        for expression, color in values.items():
            rendered = rendered.replace("{{ " + expression + " }}", color)
        self.assertNotIn("{{", rendered)
        colors = re.findall(r'(?m)^\s*(?:active-color|inactive-color|urgent-color|color)\s+"?(#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?)"?', rendered)
        self.assertEqual(len(colors), 5)
        self.assertIn('color "rgba(102, 119, 136, 0.44)"', rendered)
        self.assertEqual(len(re.findall(r"(?m)^\s*(?:active-color|inactive-color|urgent-color|color)\b", rendered)), 6)


if __name__ == "__main__":
    unittest.main()
