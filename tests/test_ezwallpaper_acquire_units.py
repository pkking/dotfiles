"""Regression tests for acquisition systemd unit paths and state sandboxing."""
import importlib.util
from pathlib import Path
import re
import ssl
import tempfile
import unittest
from unittest import mock
import urllib.error

REPO = Path(__file__).parents[1]
UNIT_DIR = REPO / "dotfiles/dot_config/systemd/user"
SOURCE_BIN_DIR = REPO / "dotfiles/dot_local/bin"
CHEZMOI_ATTRIBUTE_PREFIXES = (
    "executable_",
    "private_",
    "symlink_",
    "encrypted_",
    "readonly_",
    "empty_",
    "literal_",
    "exact_",
)


def acquire_services():
    """Return concrete acquisition services, excluding the failure handler."""
    return sorted(path for path in UNIT_DIR.glob("ezwallpaper-acquire*.service")
                  if "@" not in path.name)


def unit_sections(path: Path) -> dict[str, list[str]]:
    """Parse a systemd unit into section names and their directive lines."""
    sections: dict[str, list[str]] = {}
    section = None
    for line in path.read_text().splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            sections.setdefault(section, [])
        elif section is not None and line and not line.startswith("#"):
            sections[section].append(line)
    return sections


def source_for_deployed(deployed_name: str, source_dir: Path) -> Path | None:
    """Return the chezmoi source for a deployed basename, if it exists."""
    if deployed_name.startswith(CHEZMOI_ATTRIBUTE_PREFIXES):
        return None

    for source_name in (
        f"executable_{deployed_name}",
        f"symlink_{deployed_name}",
        f"private_{deployed_name}",
        deployed_name,
    ):
        source_path = source_dir / source_name
        if source_path.is_file():
            return source_path
    return None


NETWORK_WAIT_PATH = SOURCE_BIN_DIR / "executable_ezwallpaper-network-wait.py"
NETWORK_WAIT_SPEC = importlib.util.spec_from_file_location(
    "ezwallpaper_network_wait", NETWORK_WAIT_PATH
)
assert NETWORK_WAIT_SPEC is not None and NETWORK_WAIT_SPEC.loader is not None
NETWORK_WAIT = importlib.util.module_from_spec(NETWORK_WAIT_SPEC)
NETWORK_WAIT_SPEC.loader.exec_module(NETWORK_WAIT)


class AcquisitionUnitTests(unittest.TestCase):
    def test_proxy_readiness_gate_is_wired_and_ordered(self):
        expected_targets = {
            "ezwallpaper-acquire-wallhaven.service": "wallhaven",
            "ezwallpaper-acquire-pexel.service": "pexel",
            "ezwallpaper-acquire-bing.service": "bing",
            "wallpaper-hourly-refill.service": "wallhaven",
        }
        for filename, target in expected_targets.items():
            with self.subTest(service=filename):
                lines = (UNIT_DIR / filename).read_text().splitlines()
                pre_starts = [line for line in lines
                              if line.startswith("ExecStartPre=")]
                self.assertEqual(
                    pre_starts[0],
                    "ExecStartPre=/usr/bin/test -x %h/.local/bin/ezwallpaper",
                )
                self.assertEqual(
                    pre_starts[1],
                    "ExecStartPre=/usr/bin/python3 %h/.local/bin/ezwallpaper-network-wait.py "
                    f"--target {target}",
                )
                self.assertEqual(len(pre_starts), 2)

    def test_probe_classifies_http_responses_and_network_failures(self):
        url = NETWORK_WAIT.TARGET_URLS["wallhaven"]
        with mock.patch.object(
            NETWORK_WAIT.urllib.request, "build_opener"
        ) as build_opener:
            opener = build_opener.return_value
            opener.open.return_value.__enter__.return_value.status = 200
            self.assertTrue(NETWORK_WAIT.probe_once(url, 1))
            self.assertIsInstance(
                build_opener.call_args.args[0], NETWORK_WAIT.NoRedirectHandler
            )
            opener.open.side_effect = urllib.error.HTTPError(
                url, 302, "Found", {"Location": "https://redirect.example/"}, None
            )
            self.assertTrue(NETWORK_WAIT.probe_once(url, 1))
            opener.open.side_effect = urllib.error.HTTPError(
                url, 401, "Unauthorized", {}, None
            )
            self.assertTrue(NETWORK_WAIT.probe_once(url, 1))
            opener.open.side_effect = urllib.error.URLError("name resolution failed")
            self.assertFalse(NETWORK_WAIT.probe_once(url, 1))
            opener.open.side_effect = ssl.SSLError("TLS handshake failed")
            self.assertFalse(NETWORK_WAIT.probe_once(url, 1))

    def test_bin_exec_paths_map_to_chezmoi_sources(self):
        services = acquire_services()
        self.assertTrue(services)
        for service in services:
            for line in service.read_text().splitlines():
                if not line.startswith(("ExecStart=", "ExecStartPre=")):
                    continue
                match = re.search(r"%h/\.local/bin/([^\s]+)", line)
                if match:
                    deployed_name = match.group(1)
                    source = source_for_deployed(deployed_name, SOURCE_BIN_DIR)
                    self.assertIsNotNone(
                        source, f"{service.name}: missing source for {deployed_name}"
                    )
                    self.assertTrue(source.is_file(), source)

    def test_chezmoi_attribute_leaks_are_rejected(self):
        leaked_names = (
            "executable_ezwallpaper-acquire.py",
            "symlink_ezwallpaper-acquire.py",
            "private_ezwallpaper-acquire.py",
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            source_dir = Path(temp_dir)
            for deployed_name in leaked_names:
                (source_dir / deployed_name).touch()
            for deployed_name in leaked_names:
                with self.subTest(deployed_name=deployed_name):
                    self.assertIsNone(source_for_deployed(deployed_name, source_dir))

    def test_exec_start_uses_deployed_acquire_path(self):
        services = acquire_services()
        for service in services:
            lines = service.read_text().splitlines()
            exec_start = [line for line in lines if line.startswith("ExecStart=")]
            self.assertTrue(exec_start, service.name)
            for line in exec_start:
                with self.subTest(service=service.name, exec_start=line):
                    self.assertIn("%h/.local/bin/ezwallpaper-acquire.py", line, service.name)
            for line in lines:
                if line.startswith(("ExecStart=", "ExecStartPre=")):
                    self.assertNotIn("executable_", line, f"{service.name}: {line}")

    def test_multi_image_acquire_units_set_positive_retention_limits(self):
        for service in acquire_services():
            lines = service.read_text().splitlines()
            exec_starts = [line.partition("=")[2] for line in lines
                           if line.startswith("ExecStart=")]
            for exec_start in exec_starts:
                count_match = re.search(r"(?:^|\s)--count\s+(\d+)(?:\s|$)", exec_start)
                self.assertIsNotNone(count_match, service.name)
                if int(count_match.group(1)) <= 1:
                    continue
                for flag in ("--keep", "--max-bytes"):
                    match = re.search(rf"(?:^|\s){re.escape(flag)}\s+(\d+)(?:\s|$)",
                                      exec_start)
                    self.assertIsNotNone(match, f"{service.name}: missing {flag}")
                    self.assertGreater(int(match.group(1)), 0,
                                       f"{service.name}: {flag} must be positive")

    def test_bing_unit_does_not_prune_pool(self):
        service = UNIT_DIR / "ezwallpaper-acquire-bing.service"
        exec_starts = [line.partition("=")[2] for line in service.read_text().splitlines()
                       if line.startswith("ExecStart=")]
        self.assertTrue(exec_starts)
        for exec_start in exec_starts:
            self.assertNotRegex(exec_start, r"(?:^|\s)--(?:keep|max-bytes)(?:\s|$)")

    def test_read_only_home_units_declare_state_directory(self):
        for service in acquire_services():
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
            if service.name == "ezwallpaper-acquire-wallhaven.service":
                self.assertIn("%h/.local/share/wallpapers/ezwallpaper-mocha/landscape",
                              read_write_paths)
                self.assertIn("%h/.local/share/wallpapers/ezwallpaper-mocha/portrait",
                              read_write_paths)

    def test_bulk_and_small_channel_budgets(self):
        expected = {
            "ezwallpaper-acquire-wallhaven.service": (2, True),
            "ezwallpaper-acquire-pexel.service": (1, True),
            "wallpaper-hourly-refill.service": (1, False),
            "ezwallpaper-acquire-bing.service": (1, False),
        }
        for filename, (expected_count, has_bulk_budgets) in expected.items():
            with self.subTest(service=filename):
                commands = unit_sections(UNIT_DIR / filename).get("Service", [])
                exec_starts = [line.partition("=")[2] for line in commands
                               if line.startswith("ExecStart=")]
                self.assertEqual(len(exec_starts), expected_count)
                for command in exec_starts:
                    if has_bulk_budgets:
                        self.assertRegex(command, r"(?:^|\s)--fetch-budget 600(?:\s|$)")
                        self.assertRegex(command, r"(?:^|\s)--lock-timeout 300(?:\s|$)")
                    else:
                        self.assertNotRegex(command, r"(?:^|\s)--fetch-budget(?:\s|$)")
                        self.assertNotRegex(command, r"(?:^|\s)--lock-timeout(?:\s|$)")

    def test_failure_notification_is_wired_and_best_effort(self):
        for filename in (
            "ezwallpaper-acquire-bing.service",
            "ezwallpaper-acquire-wallhaven.service",
            "ezwallpaper-acquire-pexel.service",
            "wallpaper-hourly-refill.service",
        ):
            with self.subTest(service=filename):
                self.assertIn(
                    "OnFailure=ezwallpaper-acquire-failure@%n.service",
                    unit_sections(UNIT_DIR / filename).get("Unit", []),
                )
        handler = UNIT_DIR / "ezwallpaper-acquire-failure@.service"
        text = handler.read_text()
        self.assertIn("WALLPAPER_ACQUIRE_FAILURE unit=%i", text)
        self.assertIn("notify-send", text)
        self.assertIn("|| true", text)

    def test_hourly_refill_checks_binary_before_network_gate(self):
        service = UNIT_DIR / "wallpaper-hourly-refill.service"
        pre_starts = [line for line in unit_sections(service).get("Service", [])
                      if line.startswith("ExecStartPre=")]
        self.assertEqual(
            pre_starts,
            [
                "ExecStartPre=/usr/bin/test -x %h/.local/bin/ezwallpaper",
                "ExecStartPre=/usr/bin/python3 %h/.local/bin/ezwallpaper-network-wait.py "
                "--target wallhaven",
            ],
        )

    def test_acquire_services_preserve_sandbox_contract(self):
        for service in acquire_services():
            lines = service.read_text().splitlines()
            for directive in (
                "NoNewPrivileges=true", "PrivateTmp=true", "ProtectSystem=strict",
                "ProtectHome=read-only", "StateDirectory=ezwallpaper-acquire",
                "UMask=0077",
            ):
                with self.subTest(service=service.name, directive=directive):
                    self.assertIn(directive, lines)
            self.assertTrue(any(line.startswith("ReadWritePaths=") for line in lines))

    def test_removed_wallhaven_orientation_units_stay_absent(self):
        for name in (
            "ezwallpaper-acquire-wallhaven-landscape.service",
            "ezwallpaper-acquire-wallhaven-landscape.timer",
            "ezwallpaper-acquire-wallhaven-portrait.service",
            "ezwallpaper-acquire-wallhaven-portrait.timer",
        ):
            with self.subTest(name=name):
                self.assertFalse((UNIT_DIR / name).exists())


if __name__ == "__main__":
    unittest.main()
