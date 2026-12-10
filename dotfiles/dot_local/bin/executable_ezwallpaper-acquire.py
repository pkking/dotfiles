#!/usr/bin/env python3
"""Acquire wallpapers through the pinned ezwallpaper command-line client."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from typing import Any

PROVIDERS = {"bing", "pexel", "wallhaven"}
STATE_DIR = Path(os.environ.get(
    "XDG_STATE_HOME", str(Path.home() / ".local/state")
)) / "ezwallpaper-acquire"
DEFAULT_BINARY = Path.home() / ".local/bin/ezwallpaper"
FETCH_ATTEMPTS = 3
FETCH_RETRY_BASE_SECONDS = 5.0
FETCH_RETRY_BUDGET_SECONDS = 180.0
FETCH_TIMEOUT_SECONDS = 600.0


class AcquireError(RuntimeError):
    """Raised when acquisition cannot proceed safely."""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the provider-specific acquisition options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=sorted(PROVIDERS), required=True)
    parser.add_argument("--dir", dest="pool", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--keep", type=int)
    parser.add_argument("--max-bytes", type=int)
    parser.add_argument("--cycle-pages", type=int)
    parser.add_argument("--query")
    parser.add_argument("--orientation", choices=("landscape", "portrait"))
    parser.add_argument("--page", type=int)
    parser.add_argument("--bing-offset", type=int)
    parser.add_argument("--resolution")
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--lock-timeout", type=int, default=90)
    parser.add_argument("--fetch-budget", type=int,
                        default=int(FETCH_RETRY_BUDGET_SECONDS))
    parser.add_argument("--binary", type=Path, default=DEFAULT_BINARY,
                        help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def validate_args(args: argparse.Namespace) -> None:
    """Validate provider limits and reject irrelevant provider options."""
    limits = {"bing": (1, 8), "wallhaven": (1, 48), "pexel": (1, 64)}
    low, high = limits[args.backend]
    if args.lock_timeout < 0:
        raise AcquireError("lock-timeout must be non-negative")
    if args.fetch_budget < 1:
        raise AcquireError("fetch-budget must be positive")
    if not low <= args.count <= high:
        raise AcquireError(f"count must be between {low} and {high}")
    for value, label in ((args.keep, "keep"), (args.max_bytes, "max-bytes"),
                         (args.cycle_pages, "cycle-pages")):
        if value is not None and value < 1:
            raise AcquireError(f"{label} must be positive")
    if args.backend == "bing":
        if args.bing_offset is not None and not 0 <= args.bing_offset <= 7:
            raise AcquireError("bing-offset must be between 0 and 7")
        if args.bing_offset is not None and args.bing_offset + args.count > 8:
            raise AcquireError("bing-offset plus count must not exceed 8")
        if any((args.query, args.orientation, args.page, args.token_file,
                args.cycle_pages)):
            raise AcquireError("provider options do not apply to Bing")
    else:
        if args.page is not None and not 1 <= args.page <= 20:
            raise AcquireError("page must be between 1 and 20")
        if args.bing_offset is not None or args.resolution:
            raise AcquireError("Bing options do not apply to this provider")
        if args.backend == "wallhaven" and args.token_file:
            raise AcquireError("token-file only applies to Pexels")
        if args.backend == "pexel" and args.token_file is None:
            raise AcquireError("Pexels requires --token-file")
    if args.backend not in ("wallhaven", "pexel") and args.cycle_pages is not None:
        raise AcquireError("cycle-pages only applies to Wallhaven and Pexels")
    if args.cycle_pages is not None and args.cycle_pages > 20:
        raise AcquireError("cycle-pages must not exceed the upstream page limit of 20")
    if args.cycle_pages is not None and args.page is not None:
        raise AcquireError("use either --page or --cycle-pages, not both")


def pool_path(pool: Path) -> Path:
    """Validate the existing pool and return its canonical path."""
    if pool.is_symlink() or not pool.exists() or not pool.is_dir():
        raise AcquireError("pool must exist and must not be a symlink")
    resolved = pool.resolve(strict=True)
    if not os.access(resolved, os.W_OK | os.X_OK):
        raise AcquireError("pool is not writable")
    return resolved


def token_is_safe(path: Path) -> bool:
    """Check token metadata without reading or exposing its contents."""
    try:
        info = path.lstat()
    except OSError:
        return False
    return (stat.S_ISREG(info.st_mode) and not stat.S_ISLNK(info.st_mode)
            and info.st_mode & 0o077 == 0)


def file_hash(path: Path) -> str:
    """Return a streamed SHA-256 digest for a regular file."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def snapshot(pool: Path) -> dict[str, tuple[int, int]]:
    """Capture direct child names, sizes, and nanosecond mtimes."""
    result = {}
    for entry in pool.iterdir():
        try:
            info = entry.lstat()
        except FileNotFoundError:
            continue
        result[entry.name] = (info.st_size, info.st_mtime_ns)
    return result


def load_state(path: Path) -> dict[str, Any]:
    """Read acquisition state or initialize an empty state document."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"schema_version": 1, "pools": {}}
    except (OSError, json.JSONDecodeError) as exc:
        raise AcquireError(f"cannot read acquisition state: {exc}") from None
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("pools"), dict)):
        raise AcquireError("acquisition state has an invalid schema")
    return data


def save_state(path: Path, data: dict[str, Any]) -> None:
    """Atomically persist acquisition state with private permissions."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def validate_command_shape(command: list[str]) -> None:
    """Reject commands that put options after the fetch subcommand."""
    if len(command) < 2 or command[-2:] != ["fetch", "--json"]:
        raise AcquireError("ezwallpaper options must precede 'fetch --json'")
    if command.count("fetch") != 1:
        raise AcquireError("ezwallpaper command must contain exactly one fetch subcommand")


def command_for(args: argparse.Namespace, page: int | None) -> list[str]:
    """Build the pinned client's fetch command without invoking a shell."""
    command = [str(args.binary), "--backend", args.backend,
               "--dir", str(args.pool), "--count", str(args.count)]
    if args.backend == "bing":
        if args.bing_offset is not None:
            command += ["--bing-offset", str(args.bing_offset)]
        if args.resolution:
            command += ["--resolution", args.resolution]
    else:
        if args.query:
            command += ["--query", args.query]
        if args.orientation:
            command += ["--orientation", args.orientation]
        if page is not None:
            command += ["--page", str(page)]
        if args.backend == "pexel":
            command += ["--token-file", str(args.token_file)]
    command += ["fetch", "--json"]
    validate_command_shape(command)
    return command


def manifest_assets(stdout: str, pool: Path) -> list[dict[str, Any]]:
    """Validate fetch JSON and constrain every reported file to the pool."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        raise AcquireError("ezwallpaper returned invalid JSON") from None
    if (not isinstance(data, dict) or data.get("schema_version") != 1
            or not isinstance(data.get("assets"), list)):
        raise AcquireError("ezwallpaper returned an invalid manifest")
    assets = []
    for asset in data["assets"]:
        if (not isinstance(asset, dict) or not isinstance(asset.get("path"), str)
                or not isinstance(asset.get("source"), str)
                or type(asset.get("size_bytes")) is not int):
            raise AcquireError("ezwallpaper returned an invalid asset")
        path = Path(asset["path"])
        if not path.is_absolute():
            path = pool / path
        if path.parent.resolve() != pool or path.name in ("", ".", ".."):
            raise AcquireError("manifest asset path is outside the pool")
        assets.append({**asset, "path": path})
    return assets


def sanitized_stderr(stderr: str | bytes | None) -> str:
    """Return a short diagnostic without URLs, credentials, or response bodies.

    Args:
        stderr: Text captured from the child process.

    Returns:
        A sanitized tail of stderr, limited to 400 characters.
    """
    if isinstance(stderr, bytes):
        text = stderr.decode("utf-8", errors="replace")
    else:
        text = stderr or ""
    text = re.sub(r"https?://\S+", "[URL redacted]", text, flags=re.IGNORECASE)
    text = re.sub(r"(?is)<html\b.*", "[body redacted]", text)
    lines = []
    for line in text.splitlines():
        stripped = line.lstrip()
        serialized = False
        if stripped.startswith(("{", "[")):
            try:
                json.loads(stripped)
                serialized = True
            except json.JSONDecodeError:
                serialized = bool(re.match(
                    r"[\[{]\s*(?:\"[^\"]+\"|'[^']+'|[A-Za-z_][\w.-]*)\s*:",
                    stripped,
                ))
        if (re.search(r"(?i)response body|response\s*[:=]|body:", line)
                or serialized):
            lines.append("[body redacted]")
        else:
            lines.append(line)
    text = "\n".join(lines)
    secret_labels = (
        r"authorization|proxy-authorization|x-api-key|api-key|api_key|apikey|"
        r"access_token|refresh_token|token|secret|client_secret|password|"
        r"passwd|pwd|cookie|set-cookie"
    )
    text = re.sub(
        r"(?i)\b(cookie|set-cookie)(\s*[:=]\s*|\s+)[^\r\n]*",
        r"\1\2[redacted]", text,
    )
    text = re.sub(
        rf"(?i)\b({secret_labels})(\s*[:=]\s*|\s+)"
        r"(?:(?:bearer|basic)\s+)?(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)",
        r"\1\2[redacted]", text,
    )
    text = re.sub(r"(?i)\b(bearer|basic)\s+[^\s,;]+",
                  r"\1 [redacted]", text)
    text = re.sub(r"\b[A-Za-z0-9_+/=-]{24,}\b", "[value redacted]", text)
    text = "".join(char if char.isprintable() or char in "\n\t" else " "
                    for char in text)
    text = " ".join(text.split())
    return text[-400:]


def is_configuration_failure(stderr: str | bytes | None) -> bool:
    """Recognize non-transient child configuration diagnostics.

    Args:
        stderr: Captured child-process error output.

    Returns:
        Whether the output indicates a configuration or authentication failure.
    """
    if isinstance(stderr, bytes):
        text = stderr.decode("utf-8", errors="replace")
    else:
        text = stderr or ""
    return bool(re.search(
        r"(?i)\b(invalid (?:config(?:uration)?|argument|option|token)|"
        r"unknown (?:argument|option)|missing (?:required )?(?:token|config)|"
        r"unauthorized|forbidden|authentication failed|http(?: error)? "
        r"(?:400|401|403|404|422)\b)\b", text,
    ))


def fetch_with_retries(
        command: list[str], pool: Path,
        before: dict[str, tuple[int, int]],
        budget_seconds: int) -> subprocess.CompletedProcess[str]:
    """Run the fetch with bounded retries for transient child failures.

    Args:
        command: Validated ezwallpaper command.
        pool: Destination pool used to detect partial publication.
        before: Pool snapshot taken before the first fetch attempt.
        budget_seconds: Total retry deadline budget for this invocation.

    Returns:
        The successful child process result.

    Raises:
        AcquireError: If all attempts fail, timing out or partially publishing.
    """
    deadline = time.monotonic() + budget_seconds
    last_status = "unknown"
    last_timeout = False
    last_stderr: str | bytes | None = None
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            result = subprocess.run(
                command, text=True, capture_output=True, check=False,
                timeout=min(FETCH_TIMEOUT_SECONDS, remaining),
            )
        except subprocess.TimeoutExpired as exc:
            last_status = "timeout"
            last_timeout = True
            last_stderr = exc.stderr
        except OSError:
            raise AcquireError(
                "ezwallpaper invocation failed; status=unavailable "
                "timeout=false stderr='[process launch failed]'"
            ) from None
        else:
            if result.returncode == 0:
                return result
            last_status = str(result.returncode)
            last_timeout = False
            last_stderr = result.stderr

        if snapshot(pool) != before:
            raise AcquireError(
                "ezwallpaper fetch failed after partial publish; "
                f"status={last_status} timeout={str(last_timeout).lower()} "
                f"stderr={sanitized_stderr(last_stderr)!r}"
            )
        if (attempt == FETCH_ATTEMPTS or
                (not last_timeout and is_configuration_failure(last_stderr))):
            break
        max_delay = FETCH_RETRY_BASE_SECONDS * (2 ** (attempt - 1))
        delay = random.uniform(0, max_delay)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(delay, remaining))

    raise AcquireError(
        "ezwallpaper fetch failed; "
        f"status={last_status} timeout={str(last_timeout).lower()} "
        f"stderr={sanitized_stderr(last_stderr)!r}"
    )


def perform(args: argparse.Namespace) -> list[str]:
    """Fetch assets, suppress duplicate content, and enforce owned retention."""
    validate_args(args)
    pool = pool_path(args.pool)
    args.pool = pool
    if not args.binary.is_file() or not os.access(args.binary, os.X_OK):
        raise AcquireError("ezwallpaper is not executable")
    if args.backend == "pexel" and not token_is_safe(args.token_file):
        raise AcquireError("Pexels token file must be regular, non-symlink, mode 0600")

    state_file = STATE_DIR / "state.json"
    if args.dry_run:
        state = load_state(state_file) if state_file.exists() else {
            "schema_version": 1, "pools": {},
        }
        record = state["pools"].get(str(pool), {"entries": [], "pages": {}})
        page = args.page
        if args.backend != "bing" and args.cycle_pages is not None:
            page = int(record.get("pages", {}).get(args.backend, 1))
            if not 1 <= page <= args.cycle_pages:
                page = 1
        print(f"Fetch retry budget: {args.fetch_budget}s")
        print("Planned command: " + shlex.join(command_for(args, page)))
        released = []
        deletions = retention_plan(pool, record.get("entries", []),
                                   args.keep, args.max_bytes, released)
        for name in deletions:
            print(f"Planned deletion: {name}")
        for name in released:
            print(f"Released unverified file: {name}")
        return []

    STATE_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock_path = STATE_DIR / "lock"
    with lock_path.open("a", encoding="utf-8") as lock:
        os.chmod(lock_path, 0o600)
        deadline = time.monotonic() + args.lock_timeout
        waited = False
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if not waited:
                    print("Waiting for acquisition lock", file=sys.stderr)
                    waited = True
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise AcquireError(
                        f"another acquisition held the lock for {args.lock_timeout}s"
                    ) from None
                time.sleep(min(2, remaining))
        state = load_state(state_file)
        pool_key = str(pool)
        record = state["pools"].setdefault(pool_key, {"entries": [], "pages": {}})
        entries = record.get("entries", [])
        if (not isinstance(entries, list)
                or any(not isinstance(item, dict)
                       or not isinstance(item.get("name"), str)
                       or not isinstance(item.get("sha256"), str)
                       or not isinstance(item.get("acquired_at"), str)
                       or not isinstance(item.get("provider"), str)
                       or type(item.get("size_bytes")) is not int
                       or item["size_bytes"] < 0 for item in entries)):
            raise AcquireError("pool ownership state is invalid")
        page = None
        if args.backend != "bing":
            page = args.page
            if args.cycle_pages is not None:
                pages = record.setdefault("pages", {})
                page = int(pages.get(args.backend, 1))
                if not 1 <= page <= args.cycle_pages:
                    page = 1
        command = command_for(args, page)
        before = snapshot(pool)
        result = fetch_with_retries(command, pool, before, args.fetch_budget)
        assets = manifest_assets(result.stdout, pool)

        known_hashes = {item.get("sha256") for item in entries
                        if isinstance(item, dict)}
        output = []
        for asset in assets:
            path = asset["path"]
            if path.is_symlink() or not path.is_file():
                raise AcquireError("manifest asset is missing or not a regular file")
            digest = file_hash(path)
            if digest in known_hashes:
                if path.name not in before:
                    path.unlink()
                output.append(f"Duplicate suppressed: {path.name}")
                continue
            previous = next((item for item in entries
                             if isinstance(item, dict) and item.get("name") == path.name), None)
            if path.name in before and previous is None:
                try:
                    info = path.lstat()
                except FileNotFoundError:
                    raise AcquireError("manifest asset disappeared during publish") from None
                changed_during_run = (info.st_size, info.st_mtime_ns) != before[path.name]
                manifest_hash = asset.get("sha256")
                matches_manifest = manifest_hash is None or manifest_hash == digest
                if not changed_during_run or not matches_manifest:
                    output.append(f"Unowned pre-existing file left unmanaged: {path.name}")
                    continue
            if previous is not None:
                entries.remove(previous)
            entry = {"name": path.name, "sha256": digest,
                     "acquired_at": datetime.now(timezone.utc).isoformat(),
                     "provider": args.backend, "size_bytes": path.stat().st_size}
            entries.append(entry)
            known_hashes.add(digest)
            output.append(f"Acquired: {path.name}")

        if args.cycle_pages is not None:
            record.setdefault("pages", {})[args.backend] = (
                page % args.cycle_pages + 1)
        released = []
        deletions = retention_plan(pool, entries, args.keep, args.max_bytes,
                                   released)
        for name in released:
            entries[:] = [item for item in entries if item.get("name") != name]
            output.append(f"Released unverified file: {name}")
        for name in deletions:
            candidate = pool / name
            try:
                info = candidate.lstat()
                if (not stat.S_ISREG(info.st_mode)
                        or stat.S_ISLNK(info.st_mode)
                        or candidate.parent != pool):
                    entries[:] = [item for item in entries
                                  if item.get("name") != name]
                    continue
                entry = next((item for item in entries
                              if item.get("name") == name), None)
                if entry is None:
                    continue
                if file_hash(candidate) != entry["sha256"]:
                    entries.remove(entry)
                    output.append(f"Released unverified file: {name}")
                    continue
                info = candidate.lstat()
                if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                    entries.remove(entry)
                    continue
                candidate.unlink()
                output.append(f"Deleted by retention: {name}")
                entries.remove(entry)
            except FileNotFoundError:
                entries[:] = [item for item in entries
                              if item.get("name") != name]
            except OSError:
                continue
        record["entries"] = entries
        state["pools"][pool_key] = record
        save_state(state_file, state)
        return output


def retention_plan(pool: Path, entries: list[dict[str, Any]],
                   keep: int | None, max_bytes: int | None,
                   released: list[str] | None = None) -> list[str]:
    """Choose verified owned files to remove until requested limits are met."""
    owned = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str):
            continue
        path = pool / entry["name"]
        if path.parent != pool:
            continue
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                continue
            digest = file_hash(path)
        except OSError:
            continue
        if digest != entry.get("sha256"):
            if released is not None:
                released.append(entry["name"])
            continue
        owned.append(entry)
    owned.sort(key=lambda item: item.get("acquired_at", ""))
    remaining = list(owned)
    deletions = []
    total = sum(int(item.get("size_bytes", 0)) for item in remaining)
    while remaining and ((keep is not None and len(remaining) > keep)
                         or (max_bytes is not None and total > max_bytes)):
        oldest = remaining.pop(0)
        deletions.append(oldest["name"])
        total -= int(oldest.get("size_bytes", 0))
    return deletions


def main(argv: list[str] | None = None) -> int:
    """Run one acquisition and print non-secret status messages."""
    try:
        for line in perform(parse_args(argv)):
            print(line)
    except AcquireError as exc:
        print(f"ezwallpaper-acquire: {exc}", file=sys.stderr)
        return 1
    except BlockingIOError:
        print("ezwallpaper-acquire: another acquisition is running", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
