"""Hermetic tests for the per-source wallpaper acquisition wrapper."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SCRIPT = (Path(__file__).parents[1] / "dotfiles/dot_local/bin/"
          "executable_ezwallpaper-acquire.py")
spec = importlib.util.spec_from_file_location("ezwallpaper_acquire", SCRIPT)
acquire = importlib.util.module_from_spec(spec)
spec.loader.exec_module(acquire)


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.pool = self.root / "pool"
        self.pool.mkdir()
        self.binary = self.root / "ezwallpaper"
        self.binary.write_text("fake executable")
        self.binary.chmod(0o755)
        self.state = self.root / "state"
        self.patcher = mock.patch.object(acquire, "STATE_DIR", self.state)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def tearDown(self):
        self.temp.cleanup()

    def args(self, *extra):
        return acquire.parse_args([
            "--backend", "bing", "--dir", str(self.pool), "--count", "1",
            "--binary", str(self.binary), *extra,
        ])

    def state_record(self):
        return json.loads((self.state / "state.json").read_text())["pools"][
            str(self.pool.resolve())]

    def test_commands_put_all_global_options_before_fetch(self):
        token = self.root / "token"
        cases = [
            ("bing", ["--bing-offset", "2", "--resolution", "1920x1080"]),
            ("wallhaven", ["--query", "nature", "--orientation", "landscape",
                           "--page", "3"]),
            ("pexel", ["--query", "nature", "--orientation", "portrait",
                       "--page", "4", "--token-file", str(token)]),
        ]
        for backend, options in cases:
            with self.subTest(backend=backend):
                args = acquire.parse_args([
                    "--backend", backend, "--dir", str(self.pool), "--count", "1",
                    "--binary", str(self.binary), *options,
                ])
                command = acquire.command_for(args, page=args.page)
                acquire.validate_command_shape(command)
                self.assertEqual(command[-2:], ["fetch", "--json"])
                fetch_index = command.index("fetch")
                self.assertEqual(command[fetch_index:], ["fetch", "--json"])
                self.assertIn("--backend", command[:fetch_index])
                self.assertIn("--dir", command[:fetch_index])
                self.assertIn("--count", command[:fetch_index])

    def test_command_shape_validator_rejects_old_broken_order(self):
        broken = [str(self.binary), "fetch", "--json", "--backend", "bing",
                  "--dir", str(self.pool), "--count", "1"]
        with self.assertRaises(acquire.AcquireError):
            acquire.validate_command_shape(broken)

    def fetch_result(self, name, content=b"asset", status=0, stdout=None):
        def run(command, **kwargs):
            target = self.pool / name
            if stdout is None:
                target.write_bytes(content)
            text = stdout if stdout is not None else json.dumps({
                "schema_version": 1,
                "assets": [{"source": "bing", "path": str(target),
                            "size_bytes": len(content)}],
            })
            return mock.Mock(returncode=status, stdout=text, stderr="")
        return run

    def _manifest_result(self, name, content, write=True, manifest_hash=None):
        target = self.pool / name
        def run(command, **kwargs):
            if write:
                target.write_bytes(content)
            asset = {"source": "bing", "path": str(target),
                     "size_bytes": len(content)}
            if manifest_hash is not None:
                asset["sha256"] = manifest_hash
            text = json.dumps({"schema_version": 1, "assets": [asset]})
            return mock.Mock(returncode=0, stdout=text, stderr="")
        return run

    def test_lock_wait_retries_and_succeeds(self):
        attempts = []
        def flock(lock, operation):
            attempts.append(operation)
            if len(attempts) < 3:
                raise BlockingIOError
        with mock.patch.object(acquire.fcntl, "flock", side_effect=flock):
            with mock.patch.object(acquire.time, "sleep") as sleep:
                with mock.patch.object(acquire.subprocess, "run",
                                       side_effect=self.fetch_result("new.jpg")):
                    acquire.perform(self.args("--lock-timeout", "5"))
        self.assertEqual(len(attempts), 3)
        self.assertEqual(sleep.call_count, 2)

    def test_lock_wait_times_out_and_zero_is_immediate(self):
        with mock.patch.object(acquire.fcntl, "flock", side_effect=BlockingIOError):
            with mock.patch.object(acquire.time, "monotonic", side_effect=[0, 0, 2, 4]):
                with mock.patch.object(acquire.time, "sleep") as sleep:
                    with self.assertRaisesRegex(acquire.AcquireError,
                                                "held the lock for 3s"):
                        acquire.perform(self.args("--lock-timeout", "3"))
        self.assertEqual(sleep.call_count, 2)
        with mock.patch.object(acquire.fcntl, "flock", side_effect=BlockingIOError) as flock:
            with self.assertRaisesRegex(acquire.AcquireError, "held the lock for 0s"):
                acquire.perform(self.args("--lock-timeout", "0"))
        self.assertEqual(flock.call_count, 1)

    def test_lock_timeout_validation(self):
        with self.assertRaisesRegex(acquire.AcquireError, "lock-timeout must be non-negative"):
            acquire.perform(self.args("--lock-timeout", "-1"))
        with self.assertRaises(SystemExit):
            self.args("--lock-timeout", "not-an-int")

    def test_fetch_budget_defaults_to_180_and_sets_attempt_timeout(self):
        cases = (((), 180, 180), (("--fetch-budget", "600"), 600, 600),
                 (("--fetch-budget", "900"), 900, 600))
        for options, budget, attempt_timeout in cases:
            with self.subTest(options=options):
                args = self.args(*options)
                self.assertEqual(args.fetch_budget, budget)
                with mock.patch.object(acquire.time, "monotonic", return_value=0):
                    with mock.patch.object(
                            acquire.subprocess, "run",
                            side_effect=self.fetch_result("budget.jpg")) as runner:
                        acquire.perform(args)
                self.assertEqual(runner.call_args.kwargs["timeout"], attempt_timeout)
                for path in self.pool.iterdir():
                    path.unlink()
                import shutil
                shutil.rmtree(self.state)

    def test_fetch_budget_validation(self):
        for value in ("0", "-1"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(acquire.AcquireError,
                                            "fetch-budget must be positive"):
                    acquire.perform(self.args("--fetch-budget", value))
        with self.assertRaises(SystemExit):
            self.args("--fetch-budget", "abc")

    def test_preexisting_unchanged_asset_remains_unmanaged(self):
        existing = self.pool / "same.jpg"
        existing.write_bytes(b"asset")
        before = existing.stat()
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self._manifest_result("same.jpg", b"asset", write=False)):
            messages = acquire.perform(self.args())
        self.assertEqual(existing.stat().st_size, before.st_size)
        self.assertEqual(existing.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertTrue(any("Unowned pre-existing" in message for message in messages))
        self.assertEqual(self.state_record()["entries"], [])

    def test_preexisting_changed_matching_asset_is_adopted(self):
        existing = self.pool / "same.jpg"
        existing.write_bytes(b"old")
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self._manifest_result("same.jpg", b"asset")):
            messages = acquire.perform(self.args())
        self.assertTrue(any("Acquired: same.jpg" in message for message in messages))
        self.assertEqual(self.state_record()["entries"][0]["sha256"],
                         acquire.file_hash(existing))
        self.assertEqual(self.state_record()["entries"][0]["size_bytes"], 5)

    def test_preexisting_changed_nonmatching_asset_is_not_adopted(self):
        existing = self.pool / "same.jpg"
        existing.write_bytes(b"old")
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self._manifest_result(
                                   "same.jpg", b"new", manifest_hash="not-the-file-hash")):
            messages = acquire.perform(self.args())
        self.assertTrue(any("Unowned pre-existing" in message for message in messages))
        self.assertEqual(self.state_record()["entries"], [])

    def test_duplicate_hash_is_deleted_not_recorded(self):
        existing = self.pool / "old.jpg"
        existing.write_bytes(b"same")
        record = {"entries": [{
            "name": existing.name,
            "sha256": acquire.file_hash(existing),
            "acquired_at": "2026-01-01T00:00:00+00:00",
            "provider": "bing", "size_bytes": 4,
        }], "pages": {}}
        self.state.mkdir()
        (self.state / "state.json").write_text(json.dumps({
            "schema_version": 1, "pools": {str(self.pool.resolve()): record},
        }))
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("new.jpg", b"same")):
            messages = acquire.perform(self.args())
        self.assertFalse((self.pool / "new.jpg").exists())
        self.assertEqual([item["name"] for item in self.state_record()["entries"]],
                         ["old.jpg"])
        self.assertTrue(any("Duplicate suppressed" in item for item in messages))

    def test_same_name_with_changed_content_is_not_a_hash_duplicate(self):
        existing = self.pool / "same.jpg"
        existing.write_bytes(b"old content")
        self.state.mkdir()
        entry = {"name": existing.name, "sha256": acquire.file_hash(existing),
                 "acquired_at": "2026-01-01T00:00:00+00:00", "provider": "bing",
                 "size_bytes": len(b"old content")}
        (self.state / "state.json").write_text(json.dumps({
            "schema_version": 1,
            "pools": {str(self.pool.resolve()): {"entries": [entry], "pages": {}}},
        }))
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("same.jpg", b"new content")):
            messages = acquire.perform(self.args())
        self.assertEqual(existing.read_bytes(), b"new content")
        self.assertEqual(self.state_record()["entries"][0]["sha256"],
                         acquire.file_hash(existing))
        self.assertTrue(any("Acquired" in item for item in messages))
        self.assertFalse(any("Duplicate" in item for item in messages))

    def test_retention_count_and_bytes_only_delete_owned_entries(self):
        now = "2026-01-01T00:00:00+00:00"
        owned = []
        for name, content, stamp in (("old", b"1234", "1"),
                                     ("middle", b"5678", "2"),
                                     ("new", b"90", "3")):
            path = self.pool / name
            path.write_bytes(content)
            owned.append({"name": name, "sha256": acquire.file_hash(path),
                          "acquired_at": now + stamp, "provider": "bing",
                          "size_bytes": len(content)})
        unrelated = self.pool / "user.jpg"
        unrelated.write_bytes(b"untouched")
        deletions = acquire.retention_plan(self.pool, owned, keep=2, max_bytes=5)
        self.assertEqual(deletions, ["old", "middle"])
        for name in deletions:
            (self.pool / name).unlink()
        self.assertTrue(unrelated.exists())
        self.assertTrue((self.pool / "new").exists())

    def _write_owned_state(self, path):
        entry = {"name": path.name, "sha256": acquire.file_hash(path),
                 "acquired_at": "2026-01-01T00:00:00+00:00",
                 "provider": "bing", "size_bytes": path.stat().st_size}
        self.state.mkdir()
        (self.state / "state.json").write_text(json.dumps({
            "schema_version": 1,
            "pools": {str(self.pool.resolve()): {"entries": [entry], "pages": {}}},
        }))

    def test_retention_releases_user_reauthored_file(self):
        owned = self.pool / "owned.jpg"
        owned.write_bytes(b"original")
        self._write_owned_state(owned)
        owned.write_bytes(b"user edit")
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("new.jpg")):
            messages = acquire.perform(self.args("--keep", "1"))
        self.assertEqual(owned.read_bytes(), b"user edit")
        self.assertTrue(any("Released unverified file: owned.jpg" in m for m in messages))
        self.assertNotIn("owned.jpg", [e["name"] for e in self.state_record()["entries"]])

    def test_retention_deletes_unchanged_owned_file(self):
        owned = self.pool / "owned.jpg"
        owned.write_bytes(b"original")
        self._write_owned_state(owned)
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("new.jpg")):
            messages = acquire.perform(self.args("--keep", "1"))
        self.assertFalse(owned.exists())
        self.assertTrue(any("Deleted by retention: owned.jpg" in m for m in messages))

    def test_retention_dry_run_classifies_without_mutation(self):
        owned = self.pool / "owned.jpg"
        owned.write_bytes(b"original")
        self._write_owned_state(owned)
        owned.write_bytes(b"user edit")
        clean = self.pool / "clean.jpg"
        clean.write_bytes(b"unchanged")
        state_path = self.state / "state.json"
        state_data = json.loads(state_path.read_text())
        state_data["pools"][str(self.pool.resolve())]["entries"].append({
            "name": clean.name, "sha256": acquire.file_hash(clean),
            "acquired_at": "2026-01-02T00:00:00+00:00", "provider": "bing",
            "size_bytes": clean.stat().st_size,
        })
        newer = self.pool / "newer.jpg"
        newer.write_bytes(b"also unchanged")
        state_data["pools"][str(self.pool.resolve())]["entries"].append({
            "name": newer.name, "sha256": acquire.file_hash(newer),
            "acquired_at": "2026-01-03T00:00:00+00:00", "provider": "bing",
            "size_bytes": newer.stat().st_size,
        })
        state_path.write_text(json.dumps(state_data))
        before_state = state_path.read_bytes()
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=AssertionError("binary invoked")):
            with mock.patch("builtins.print") as printer:
                acquire.perform(self.args("--dry-run", "--keep", "1"))
        output = " ".join(str(call) for call in printer.call_args_list)
        self.assertIn("Released unverified file: owned.jpg", output)
        self.assertIn("Planned deletion: clean.jpg", output)
        self.assertEqual(owned.read_bytes(), b"user edit")
        self.assertEqual(clean.read_bytes(), b"unchanged")
        self.assertEqual((self.state / "state.json").read_bytes(), before_state)

    def test_retention_skips_candidate_that_disappears_or_becomes_symlink(self):
        for replacement in ("missing", "symlink"):
            with self.subTest(replacement=replacement):
                owned = self.pool / f"owned-{replacement}.jpg"
                owned.write_bytes(b"original")
                self._write_owned_state(owned)
                original_plan = acquire.retention_plan
                def mutate_after_plan(*args, **kwargs):
                    result = original_plan(*args, **kwargs)
                    owned.unlink()
                    if replacement == "symlink":
                        owned.symlink_to(self.root / "outside")
                    return result
                with mock.patch.object(acquire, "retention_plan", side_effect=mutate_after_plan):
                    with mock.patch.object(acquire.subprocess, "run",
                                           side_effect=self.fetch_result(f"new-{replacement}.jpg")):
                        messages = acquire.perform(self.args("--keep", "1"))
                self.assertTrue(owned.is_symlink() if replacement == "symlink" else not owned.exists())
                self.assertFalse(any("Deleted by retention" in m for m in messages))
                (self.state / "state.json").unlink()
                import shutil
                shutil.rmtree(self.state)
                for item in self.pool.iterdir():
                    item.unlink()

    def test_bad_manifest_fails_without_pruning(self):
        old = self.pool / "owned.jpg"
        old.write_bytes(b"old")
        self.state.mkdir()
        record = {"entries": [{"name": old.name, "sha256": acquire.file_hash(old),
                              "acquired_at": "1", "provider": "bing",
                              "size_bytes": 3}], "pages": {}}
        (self.state / "state.json").write_text(json.dumps({
            "schema_version": 1, "pools": {str(self.pool.resolve()): record},
        }))
        bad = self.fetch_result("ignored", stdout="not json")
        with mock.patch.object(acquire.subprocess, "run", side_effect=bad):
            with self.assertRaises(acquire.AcquireError):
                acquire.perform(self.args("--keep", "1"))
        self.assertEqual(old.read_bytes(), b"old")
        self.assertFalse((self.pool / "ignored").exists())

    def test_transient_fetch_failure_retries_and_succeeds(self):
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            if len(calls) == 1:
                return mock.Mock(returncode=7, stdout="", stderr="temporary network error")
            return self.fetch_result("recovered.jpg")(command, **kwargs)

        with mock.patch.object(acquire.subprocess, "run", side_effect=run):
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                acquire.perform(self.args())
        self.assertEqual(len(calls), 2)
        self.assertTrue((self.pool / "recovered.jpg").exists())

    def test_retry_exhaustion_surfaces_sanitized_diagnostic(self):
        def fail(command, **kwargs):
            return mock.Mock(
                returncode=9, stdout="",
                stderr=("temporary network error https://example.test/path?token=SECRET "
                        "authorization: Bearer SECRET_BEARER\n{response: private body}"),
            )

        with mock.patch.object(acquire.subprocess, "run", side_effect=fail) as runner:
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaises(acquire.AcquireError) as raised:
                    acquire.perform(self.args())
        self.assertEqual(runner.call_count, acquire.FETCH_ATTEMPTS)
        message = str(raised.exception)
        self.assertIn("status=9 timeout=false", message)
        self.assertIn("temporary network error", message)
        self.assertNotIn("SECRET", message)
        self.assertNotIn("SECRET_BEARER", message)
        self.assertNotIn("example.test", message)
        self.assertNotIn("private body", message)

    def test_child_configuration_error_does_not_retry(self):
        failure = mock.Mock(returncode=2, stdout="", stderr="invalid configuration")
        with mock.patch.object(acquire.subprocess, "run", return_value=failure) as runner:
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaises(acquire.AcquireError):
                    acquire.perform(self.args())
        self.assertEqual(runner.call_count, 1)

    def test_partial_publish_failure_does_not_retry(self):
        calls = []

        def publish_then_fail(command, **kwargs):
            calls.append(command)
            (self.pool / "partial.jpg").write_bytes(b"partial")
            return mock.Mock(returncode=7, stdout="", stderr="temporary network error")

        with mock.patch.object(acquire.subprocess, "run", side_effect=publish_then_fail):
            with self.assertRaisesRegex(acquire.AcquireError, "partial publish"):
                acquire.perform(self.args("--fetch-budget", "600"))
        self.assertEqual(len(calls), 1)

    def test_validation_error_does_not_retry(self):
        invalid = self.fetch_result("ignored", stdout="not json")
        with mock.patch.object(acquire.subprocess, "run", side_effect=invalid) as runner:
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaisesRegex(acquire.AcquireError, "invalid JSON"):
                    acquire.perform(self.args())
        self.assertEqual(runner.call_count, 1)

    def test_negative_returncode_is_retryable_and_surfaced(self):
        failure = mock.Mock(returncode=-9, stdout="", stderr="child terminated")
        with mock.patch.object(acquire.subprocess, "run", return_value=failure) as runner:
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaises(acquire.AcquireError) as raised:
                    acquire.perform(self.args())
        self.assertEqual(runner.call_count, acquire.FETCH_ATTEMPTS)
        self.assertIn("status=-9 timeout=false", str(raised.exception))
        self.assertIn("child terminated", str(raised.exception))

    def test_timeout_with_bytes_stderr_is_surfaced(self):
        failure = acquire.subprocess.TimeoutExpired(
            [str(self.binary)], timeout=acquire.FETCH_TIMEOUT_SECONDS,
            stderr=b"temporary network timeout",
        )
        with mock.patch.object(acquire.subprocess, "run", side_effect=failure) as runner:
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaises(acquire.AcquireError) as raised:
                    acquire.perform(self.args())
        self.assertEqual(runner.call_count, acquire.FETCH_ATTEMPTS)
        self.assertIn("status=timeout timeout=true", str(raised.exception))
        self.assertIn("temporary network timeout", str(raised.exception))

    def test_nonzero_fetch_fails_without_pruning(self):
        old = self.pool / "owned.jpg"
        old.write_bytes(b"old")
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("new", status=9)):
            with mock.patch.object(acquire.random, "uniform", return_value=0):
                with self.assertRaisesRegex(acquire.AcquireError, "status=9"):
                    acquire.perform(self.args("--keep", "1"))
        self.assertTrue(old.exists())

    def test_manifest_path_outside_pool_is_rejected(self):
        elsewhere = self.root / "outside"
        elsewhere.write_text("keep")
        response = json.dumps({"schema_version": 1, "assets": [{
            "source": "bing", "path": str(elsewhere), "size_bytes": 4,
        }]})
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=self.fetch_result("unused", stdout=response)):
            with self.assertRaisesRegex(acquire.AcquireError, "outside"):
                acquire.perform(self.args())
        self.assertEqual(elsewhere.read_text(), "keep")

    def test_symlink_pool_is_refused(self):
        alias = self.root / "alias"
        alias.symlink_to(self.pool, target_is_directory=True)
        with self.assertRaises(acquire.AcquireError):
            acquire.perform(acquire.parse_args([
                "--backend", "bing", "--dir", str(alias), "--count", "1",
                "--binary", str(self.binary),
            ]))

    def test_dry_run_does_not_mutate_filesystem_or_run_binary(self):
        prior = self.pool / "user.jpg"
        prior.write_bytes(b"keep")
        before = {path.name: path.read_bytes() for path in self.pool.iterdir()}
        with mock.patch.object(acquire.subprocess, "run",
                               side_effect=AssertionError("binary invoked")):
            with mock.patch("builtins.print") as printer:
                acquire.perform(self.args("--dry-run", "--keep", "1",
                                      "--fetch-budget", "600"))
        self.assertEqual({path.name: path.read_bytes() for path in self.pool.iterdir()},
                         before)
        self.assertFalse(self.state.exists())
        output = " ".join(str(c) for c in printer.call_args_list)
        self.assertIn("Planned command", output)
        self.assertIn("Fetch retry budget: 600s", output)

    def test_page_cycle_advances_and_wraps(self):
        args = acquire.parse_args([
            "--backend", "wallhaven", "--dir", str(self.pool), "--count", "1",
            "--cycle-pages", "2", "--binary", str(self.binary),
        ])
        pages = []
        def run(command, **kwargs):
            pages.append(command[command.index("--page") + 1])
            filename = f"image-{len(pages)}"
            target = self.pool / filename
            target.write_bytes(filename.encode())
            return mock.Mock(returncode=0, stdout=json.dumps({
                "schema_version": 1, "assets": [{"source": "wallhaven",
                    "path": str(target), "size_bytes": len(filename)}],
            }), stderr="")
        with mock.patch.object(acquire.subprocess, "run", side_effect=run):
            acquire.perform(args)
            acquire.perform(args)
            acquire.perform(args)
        self.assertEqual(pages, ["1", "2", "1"])

    def test_sanitized_stderr_redacts_short_credentials(self):
        cases = [
            ("Bearer short", "Bearer [redacted]"),
            ("Basic dXNlcjpwYXNz", "Basic [redacted]"),
            ("password=hunter2", "password=[redacted]"),
            ("x-api-key: abc", "x-api-key: [redacted]"),
            ("Cookie: sid=abc", "Cookie: [redacted]"),
        ]
        for diagnostic, expected in cases:
            with self.subTest(diagnostic=diagnostic):
                result = acquire.sanitized_stderr(diagnostic)
                self.assertIn(expected, result)
                self.assertNotIn(diagnostic.split()[-1], result)
        self.assertEqual(acquire.sanitized_stderr("connection reset by peer"),
                         "connection reset by peer")
        self.assertEqual(acquire.sanitized_stderr("http error 429"),
                         "http error 429")
        self.assertEqual(
            acquire.sanitized_stderr("[Errno 111] Connection refused"),
            "[Errno 111] Connection refused",
        )
        self.assertEqual(acquire.sanitized_stderr("[WinError 10061]"),
                         "[WinError 10061]")
        for diagnostic, expected in (
            ("Cookie: sid=abc; session=def", "Cookie: [redacted]"),
            ("token: 'abc def'", "token: [redacted]"),
        ):
            with self.subTest(diagnostic=diagnostic):
                result = acquire.sanitized_stderr(diagnostic)
                self.assertEqual(result, expected)
                self.assertNotIn("abc", result)
                self.assertNotIn("def", result)
        self.assertEqual(acquire.sanitized_stderr("https://example.test/path"),
                         "[URL redacted]")
        for diagnostic in (None, b"", b"Bearer short"):
            with self.subTest(diagnostic=diagnostic):
                self.assertIsInstance(acquire.sanitized_stderr(diagnostic), str)

    def test_token_never_appears_in_output(self):
        secret = "DO_NOT_LEAK_TEST_TOKEN"
        token = self.root / "token"
        token.write_text(secret)
        token.chmod(0o600)
        args = acquire.parse_args([
            "--backend", "pexel", "--dir", str(self.pool), "--count", "1",
            "--token-file", str(token), "--binary", str(self.binary), "--dry-run",
        ])
        with mock.patch("builtins.print") as printer:
            acquire.perform(args)
        output = " ".join(str(call) for call in printer.call_args_list)
        self.assertNotIn(secret, output)
        self.assertIn(str(token), output)


if __name__ == "__main__":
    unittest.main()
