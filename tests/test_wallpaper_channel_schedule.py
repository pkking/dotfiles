"""Hermetic checks for wallpaper acquisition schedules and commands."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
UNIT_DIR = ROOT / "dotfiles/dot_config/systemd/user"


def unit_values(path: Path) -> dict[str, dict[str, str]]:
    """Parse simple systemd key/value unit files without invoking systemd."""
    sections: dict[str, dict[str, str]] = {}
    section = ""
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            sections.setdefault(section, {})
        elif "=" in line:
            key, value = line.split("=", 1)
            # Repeated ExecStart directives are represented as newline-
            # separated values.
            previous = sections.setdefault(section, {}).get(key)
            sections[section][key] = (
                f"{previous}\n{value}" if previous else value
            )
    return sections


class WallpaperChannelScheduleTest(unittest.TestCase):
    def test_acquisition_timers(self) -> None:
        expected = {
            "ezwallpaper-acquire-bing.timer": (
                "*-*-* 09:00", "true", "ezwallpaper-acquire-bing.service",
            ),
            "ezwallpaper-acquire-wallhaven.timer": (
                "*-*-* 00/6:20",
                "true",
                "ezwallpaper-acquire-wallhaven.service",
            ),
            "ezwallpaper-acquire-pexel.timer": (
                "*-*-* 00/12:50", "true", "ezwallpaper-acquire-pexel.service",
            ),
            "wallpaper-hourly-refill.timer": (
                "*-*-* *:35", "false", "wallpaper-hourly-refill.service",
            ),
        }
        for filename, (calendar, persistent, service) in expected.items():
            with self.subTest(timer=filename):
                timer = unit_values(UNIT_DIR / filename)["Timer"]
                self.assertEqual(timer["OnCalendar"], calendar)
                self.assertEqual(timer["Persistent"], persistent)
                self.assertEqual(timer["Unit"], service)

    def test_acquisition_and_top_up_commands(self) -> None:
        expected = {
            "ezwallpaper-acquire-bing.service": ("bing", "1", None, None),
            "ezwallpaper-acquire-wallhaven.service": (
                "wallhaven", "12", "40", "300000000",
            ),
            "ezwallpaper-acquire-pexel.service": (
                "pexel", "8", "40", "300000000",
            ),
            "wallpaper-hourly-refill.service": (
                "wallhaven", "2", "40", "300000000",
            ),
        }
        for filename, (backend, count, keep, max_bytes) in expected.items():
            with self.subTest(service=filename):
                service = unit_values(UNIT_DIR / filename)["Service"]
                commands = service["ExecStart"].splitlines()
                self.assertTrue(commands)
                for command in commands:
                    self.assertIn(
                        "%h/.local/bin/ezwallpaper-acquire.py", command,
                    )
                    self.assertIn(f"--backend {backend}", command)
                    self.assertIn(f"--count {count}", command)
                    if keep is not None:
                        self.assertIn(f"--keep {keep}", command)
                        self.assertIn(f"--max-bytes {max_bytes}", command)
        refill = unit_values(
            UNIT_DIR / "wallpaper-hourly-refill.service"
        )["Service"]
        command = refill["ExecStart"]
        self.assertIn(
            "--dir %h/.local/share/wallpapers/ezwallpaper-mocha/landscape",
            command,
        )
        self.assertIn("--orientation landscape", command)
        self.assertIn("--cycle-pages 20", command)
        self.assertEqual(
            refill["ReadWritePaths"],
            "%h/.local/share/wallpapers/ezwallpaper-mocha/landscape",
        )
        refill_pre_starts = refill["ExecStartPre"].splitlines()
        self.assertEqual(
            refill_pre_starts[0],
            "/usr/bin/test -x %h/.local/bin/ezwallpaper",
        )
        self.assertEqual(
            refill_pre_starts[1],
            "/usr/bin/python3 %h/.local/bin/ezwallpaper-network-wait.py "
            "--target wallhaven",
        )

    def test_retired_refill_files_are_absent(self) -> None:
        self.assertFalse(
            (
                ROOT
                / "dotfiles/dot_local/bin/"
                "executable_wallpaper-hourly-refill.py"
            ).exists()
        )
        self.assertFalse(
            (
                ROOT / "tests" / "test_wallpaper_hourly_refill.py"
            ).exists()
        )


if __name__ == "__main__":
    unittest.main()
