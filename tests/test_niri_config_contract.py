"""Offline contract checks for the managed Niri configuration."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NIRI_DIR = ROOT / "dotfiles/dot_config/niri"
CONFIG = NIRI_DIR / "private_config.kdl"
COLORS = NIRI_DIR / "create_colors.kdl"


def _blocks(source: str, name: str) -> list[str]:
    """Return bodies for named KDL blocks at the current structural level."""
    found: list[str] = []
    depth = 0
    i = 0
    while i < len(source):
        if source.startswith("//", i):
            end = source.find("\n", i)
            i = len(source) if end < 0 else end + 1
            continue
        if source[i] == '"':
            i += 1
            while i < len(source):
                if source[i] == "\\":
                    i += 2
                elif source[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            continue
        if depth == 0:
            match = re.match(r"([A-Za-z_][\w-]*)\s*\{", source[i:])
            if match and match.group(1) == name:
                start = i + match.end()
                level = 1
                j = start
                while j < len(source) and level:
                    if source.startswith("//", j):
                        end = source.find("\n", j)
                        j = len(source) if end < 0 else end + 1
                        continue
                    if source[j] == '"':
                        j += 1
                        while j < len(source):
                            if source[j] == "\\":
                                j += 2
                            elif source[j] == '"':
                                j += 1
                                break
                            else:
                                j += 1
                        continue
                    if source[j] == "{":
                        level += 1
                    elif source[j] == "}":
                        level -= 1
                    j += 1
                if level == 0:
                    found.append(source[start : j - 1])
                    i = j
                    continue
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
        i += 1
    return found


def _flat(text: str) -> str:
    return " ".join(text.split())


def _without_line_comments(text: str) -> str:
    """Remove KDL line comments without treating comment markers in strings as comments."""
    result: list[str] = []
    i = 0
    while i < len(text):
        if text.startswith("//", i):
            end = text.find("\n", i)
            if end < 0:
                break
            result.append("\n")
            i = end + 1
        elif text[i] == '"':
            start = i
            i += 1
            while i < len(text):
                if text[i] == "\\":
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            result.append(text[start:i])
        else:
            result.append(text[i])
            i += 1
    return "".join(result)


def _bind_entries(block: str) -> list[str]:
    """Return individual bind entries, preserving nested braces and quoted strings."""
    entries: list[str] = []
    depth = 0
    entry_start = 0
    i = 0
    while i < len(block):
        if block.startswith("//", i):
            end = block.find("\n", i)
            i = len(block) if end < 0 else end + 1
            continue
        if block[i] == '"':
            i += 1
            while i < len(block):
                if block[i] == "\\":
                    i += 2
                elif block[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            continue
        if block[i] == "{":
            depth += 1
        elif block[i] == "}":
            depth -= 1
            if depth == 0:
                entries.append(block[entry_start : i + 1])
                entry_start = i + 1
        i += 1
    return entries


def _has_bind(block: str, key: str, action: str) -> bool:
    action_pattern = r"\s+".join(re.escape(part) for part in action.split())
    action_pattern = rf"(?<![\w-]){action_pattern}(?![\w-])"
    for entry in _bind_entries(block):
        normalized = _flat(entry).replace('"', "")
        if re.search(rf"(?m)^\s*{re.escape(key)}(?=\s|$)", entry) and re.search(action_pattern, normalized):
            return True
    return False


class NiriConfigContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = CONFIG.read_text(encoding="utf-8")
        cls.colors = COLORS.read_text(encoding="utf-8") if COLORS.is_file() else ""

    def test_colors_are_seeded_by_a_required_include(self) -> None:
        content_lines = [line.strip() for line in self.config.splitlines() if line.strip()]
        self.assertTrue(
            content_lines and re.fullmatch(r'include\s+"colors\.kdl"', content_lines[0]),
            'private_config.kdl must begin with include "colors.kdl"',
        )
        layout_blocks = _blocks(self.config, "layout")
        self.assertTrue(layout_blocks, "Niri config must retain its layout block")
        layout = _flat(_without_line_comments(layout_blocks[0]))
        for name in ("focus-ring", "border", "shadow"):
            self.assertFalse(
                re.search(rf"\b{name}\s*\{{[^}}]*(?:active-color|inactive-color|urgent-color|color)\s+", layout),
                f"{name} colors must live in the create_colors.kdl seed, not private_config.kdl",
            )
        self.assertTrue(COLORS.is_file(), "create_colors.kdl seed file must exist")
        color_layouts = _blocks(self.colors, "layout")
        self.assertTrue(color_layouts, "create_colors.kdl must define layout colors")
        colors = _flat(color_layouts[0])
        for expression, message in (
            (r"focus-ring\s*\{[^}]*active-color\s+", "seed must define focus-ring active-color"),
            (r"border\s*\{[^}]*active-color\s+", "seed must define border colors"),
            (r"shadow\s*\{[^}]*color\s+", "seed must define shadow color"),
        ):
            self.assertRegex(colors, expression, message)

    def test_focus_follows_mouse_contract(self) -> None:
        inputs = _blocks(self.config, "input")
        self.assertTrue(inputs, "Niri config must contain an input block")
        input_config = _flat(_without_line_comments(inputs[0]))
        self.assertRegex(
            input_config,
            r'\bfocus-follows-mouse\s+max-scroll-amount\s*=\s*"0%"',
            'input must enable focus-follows-mouse with max-scroll-amount="0%"',
        )
        self.assertNotRegex(
            _without_line_comments(self.config),
            r"\boutputs-only\s*=",
            "outputs-only is not supported by installed niri 26.04",
        )

    def test_niri_and_noctalia_rules(self) -> None:
        debug = _blocks(self.config, "debug")
        self.assertTrue(debug, "debug block must enable XDG activation compatibility")
        self.assertRegex(_flat(debug[0]), r"\bhonor-xdg-activation-with-invalid-serial\b")
        rules = _blocks(self.config, "window-rule")
        self.assertTrue(any(re.search(r'app-id\s*=\s*"dev\.noctalia\.Noctalia"', _flat(r)) and
                            re.search(r"\bopen-floating\s+true\b", _flat(r)) and
                            re.search(r"\bdefault-column-width\s*\{\s*fixed\s+1080\s*;?\s*\}", _flat(r)) and
                            re.search(r"\bdefault-window-height\s*\{\s*fixed\s+920\s*;?\s*\}", _flat(r)) for r in rules),
                        "Noctalia window-rule must float at fixed 1080x920")
        self.assertTrue(any(re.search(r"background-effect\s*\{[^}]*blur\s+true[^}]*xray\s+false", _flat(r)) for r in rules),
                            "global window-rule must enable blur with xray false")
        layers = _blocks(self.config, "layer-rule")
        normalized_layers = [_flat(layer) for layer in layers]
        self.assertTrue(any(re.search(r'noctalia-\(bar-.*notification.*dock.*panel.*attached-panel.*osd\)', rule) for rule in normalized_layers),
                        "layer-rule must cover Noctalia bar, notification, dock, panel, attached-panel and OSD")
        self.assertTrue(any("noctalia-window-switcher" in rule for rule in normalized_layers),
                        "layer-rule must cover noctalia-window-switcher")
        blur = _blocks(self.config, "blur")
        self.assertTrue(blur and re.search(r"\bpasses\s+2\b", _flat(blur[0])), "top-level blur must use passes 2")

    def test_keybinds_and_environment_contract(self) -> None:
        binds = _blocks(self.config, "binds")
        self.assertTrue(binds, "Niri config must contain binds block")
        content = binds[0]
        for key, action in (
            ("Mod+Shift+Comma", "settings-toggle"), ("Mod+N", "notification-invoke-latest"),
            ("Alt+Tab", "window-switcher hold"), ("Alt+Shift+Tab", "window-switcher hold"),
            ("Mod+Print", "screenshot-region --annotate"),
            ("XF86AudioRaiseVolume", "noctalia msg volume-up"),
            ("XF86AudioLowerVolume", "noctalia msg volume-down"),
            ("XF86AudioMute", "noctalia msg volume-mute"),
            ("XF86MonBrightnessUp", "noctalia msg brightness-up"),
            ("XF86MonBrightnessDown", "noctalia msg brightness-down"),
        ):
            self.assertTrue(_has_bind(content, key, action), f'{key} must invoke {action}')
        for key in (
            "XF86AudioRaiseVolume", "XF86AudioLowerVolume", "XF86AudioMute",
            "XF86MonBrightnessUp", "XF86MonBrightnessDown",
        ):
            entry = next((entry for entry in _bind_entries(content) if re.search(
                rf"(?m)^\s*{re.escape(key)}(?=\s|$)", entry
            )), "")
            self.assertTrue(entry, f"{key} bind must exist")
            self.assertRegex(entry, r"allow-when-locked\s*=\s*true", f"{key} must remain available while locked")
        for key, fallback in (
            ("XF86AudioRaiseVolume", "wpctl set-volume"),
            ("XF86AudioLowerVolume", "wpctl set-volume"),
            ("XF86AudioMute", "wpctl set-mute"),
            ("XF86MonBrightnessUp", "brightnessctl"),
            ("XF86MonBrightnessDown", "brightnessctl"),
        ):
            self.assertTrue(_has_bind(content, key, fallback), f"{key} must contain {fallback} fallback")
        self.assertRegex(self.config, r"(?m)^cursor\s*\{", "cursor block must exist")
        cursor = _blocks(self.config, "cursor")
        self.assertTrue(cursor and re.search(r"\bxcursor-size\s+24\b", cursor[0]),
                        "cursor must pin xcursor-size 24")
        self.assertNotRegex(_without_line_comments(cursor[0]), r"\bxcursor-theme\b",
                            "cursor must not pin a theme that may not be installed")
        self.assertTrue(_blocks(self.config, "environment"), "environment block must exist")

    def test_noctalia_is_started_by_systemd_not_niri(self) -> None:
        self.assertNotRegex(self.config, r'(?m)^\s*spawn-at-startup\s+"noctalia"',
                            "spawn-at-startup noctalia must be removed")
        self.assertNotRegex(self.config, r"/opt/v2rayn-bin/v2rayN",
                            "removed v2rayN must not be spawned by the managed Niri config")
        service_path = ROOT / "dotfiles/dot_config/systemd/user/noctalia.service"
        self.assertTrue(service_path.is_file(), "managed noctalia.service must exist")
        service = service_path.read_text(encoding="utf-8")
        for pattern, message in ((r"(?m)^Type=notify$", "service must use Type=notify"),
                                 (r"(?m)^Restart=on-failure$", "service must restart on failure"),
                                 (r"(?m)^WantedBy=niri\.service$", "service must be wanted by niri.service")):
            self.assertRegex(service, pattern, message)

    @unittest.skipUnless(shutil.which("niri"), "niri validator is not installed")
    def test_niri_validator_requires_and_accepts_included_colors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            (temp / "config.kdl").write_text(self.config, encoding="utf-8")
            (temp / "colors.kdl").write_text(self.colors, encoding="utf-8")
            valid = subprocess.run(["niri", "validate", "-c", str(temp / "config.kdl")], capture_output=True, text=True)
            self.assertEqual(valid.returncode, 0, f"niri validate must accept config + colors.kdl:\n{valid.stdout}\n{valid.stderr}")
            (temp / "colors.kdl").unlink()
            missing = subprocess.run(["niri", "validate", "-c", str(temp / "config.kdl")], capture_output=True, text=True)
            self.assertNotEqual(missing.returncode, 0, "niri validate must reject config when required colors.kdl is missing")


if __name__ == "__main__":
    unittest.main()
