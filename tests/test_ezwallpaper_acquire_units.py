"""Regression tests for acquisition systemd unit paths and state sandboxing."""
from pathlib import Path
import re
import unittest

REPO = Path(__file__).parents[1]
UNIT_DIR = REPO / "dotfiles/dot_config/systemd/user"
SOURCE_BIN_DIR = REPO / "dotfiles/dot_local/bin"


class AcquisitionUnitTests(unittest.TestCase):
    def test_bin_exec_paths_map_to_chezmoi_sources(self):
        services = sorted(UNIT_DIR.glob("ezwallpaper-acquire*.service"))
        self.assertTrue(services)
        for service in services:
            for line in service.read_text().splitlines():
                if not line.startswith(("ExecStart=", "ExecStartPre=")):
                    continue
                match = re.search(r"%h/\.local/bin/([^\s]+)", line)
                if match:
                    deployed_name = match.group(1)
                    source_names = (
                        deployed_name,
                        f"executable_{deployed_name}",
                        f"symlink_{deployed_name}",
                    )
                    self.assertTrue(any((SOURCE_BIN_DIR / name).is_file()
                                        for name in source_names),
                                    f"{service.name}: missing source for {deployed_name}")

    def test_read_only_home_units_declare_state_directory(self):
        for service in sorted(UNIT_DIR.glob("ezwallpaper-acquire*.service")):
            lines = service.read_text().splitlines()
            if "ProtectHome=read-only" not in lines:
                continue
            self.assertIn("StateDirectory=ezwallpaper-acquire", lines, service.name)
            read_write_paths = " ".join(
                line.partition("=")[2] for line in lines
                if line.startswith("ReadWritePaths=")
            )
            self.assertNotIn(".local/state/ezwallpaper-acquire", read_write_paths,
                             service.name)
            self.assertIn("%h/.local/share/wallpapers/ezwallpaper-mocha/", read_write_paths,
                          service.name)


if __name__ == "__main__":
    unittest.main()
