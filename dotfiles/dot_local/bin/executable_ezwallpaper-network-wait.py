#!/usr/bin/env python3
"""Wait for an HTTPS response before starting wallpaper acquisition."""

import argparse
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request


TARGET_URLS = {
    "wallhaven": "https://wallhaven.cc/api/v1/search?q=nature&purity=100&page=1",
    "pexel": "https://api.pexels.com",
    "bing": "https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=1&mkt=en-US",
}
REQUEST_TIMEOUT_SECONDS = 10


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Treat a redirect response itself as proof of HTTP reachability."""

    def redirect_request(self, request, response, code, message, headers, new_url):
        """Do not follow redirects; classify their HTTP status as reachable."""
        return None


def probe_once(url: str, timeout: float) -> bool:
    """Return whether an HTTPS endpoint produced any HTTP response.

    HTTP error statuses are responses too, and therefore demonstrate that DNS,
    TCP, and TLS setup completed. Network and TLS errors indicate not-ready.
    No response content or headers are read or printed.
    """
    try:
        opener = urllib.request.build_opener(NoRedirectHandler())
        with opener.open(url, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True
    except (urllib.error.URLError, OSError, TimeoutError, ssl.SSLError, socket.timeout):
        return False


def positive_int(value: str) -> int:
    """Parse a strictly positive integer for CLI durations."""
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=sorted(TARGET_URLS), required=True)
    parser.add_argument("--timeout", type=positive_int, default=120)
    parser.add_argument("--interval", type=positive_int, default=5)
    return parser.parse_args()


def wait_for_response(url: str, timeout: int, interval: int) -> bool:
    """Retry short HTTPS probes until a response or the time budget expires."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        if probe_once(url, min(REQUEST_TIMEOUT_SECONDS, remaining)):
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        time.sleep(min(interval, remaining))


def main() -> int:
    """Wait until the selected provider endpoint responds or the budget expires."""
    args = parse_args()
    started = time.monotonic()
    result: list[bool] = []

    def run_probes() -> None:
        """Run blocking urllib work away from the deadline-enforcing thread."""
        result.append(wait_for_response(
            TARGET_URLS[args.target], args.timeout, args.interval
        ))

    worker = threading.Thread(target=run_probes, daemon=True)
    worker.start()
    worker.join(args.timeout)
    elapsed = time.monotonic() - started
    if result and result[0]:
        print(f"Network ready for {args.target} after {elapsed:.1f}s")
        return 0

    print(f"Network not ready for {args.target} after {elapsed:.1f}s (timeout)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
