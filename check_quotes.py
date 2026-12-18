"""Zero-dependency verification script for Quote Generator with History."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from typing import Any


def request_json(
    url: str, method: str = "GET", timeout: float = 10.0
) -> tuple[int, dict[str, Any]]:
    """Perform an HTTP request and parse its JSON body (including on HTTP errors)."""
    req = urllib.request.Request(url, method=method)
    if method == "POST":
        req.add_header("Content-Type", "application/json")
        data = b"{}"
    else:
        data = None

    try:
        with urllib.request.urlopen(req, data=data, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as json_exc:
            raise RuntimeError(
                f"HTTP {exc.code} from {url} returned non-JSON body: {raw[:200]}"
            ) from json_exc
        return exc.code, payload


def assert_no_duplicate_texts(history: list[dict[str, Any]]) -> None:
    texts = [item.get("text") for item in history]
    if len(texts) != len(set(texts)):
        raise AssertionError("Duplicate quote text found in history.")


def run_checks(base_url: str, after_restart: bool) -> bool:
    base = base_url.rstrip("/")
    passed = True

    def record_pass(msg: str) -> None:
        print(f"[PASS] {msg}")

    def record_fail(msg: str) -> None:
        nonlocal passed
        passed = False
        print(f"[FAIL] {msg}")

    # 1. Health check
    try:
        status, health = request_json(f"{base}/health")
        if status == 200 and health.get("status") == "ok":
            record_pass("/health returned 200 {'status': 'ok'}")
        else:
            record_fail(f"/health unexpected response: status={status}, body={health}")
    except Exception as exc:
        record_fail(f"/health check failed: {exc}")
        return False

    # 2. History endpoint check
    try:
        status, hist_data = request_json(f"{base}/api/history")
        history = hist_data.get("history")
        if status == 200 and isinstance(history, list):
            assert_no_duplicate_texts(history)
            record_pass(f"/api/history returned 200 with {len(history)} unique item(s)")
        else:
            record_fail(f"/api/history unexpected response: status={status}, body={hist_data}")
            return False
    except Exception as exc:
        record_fail(f"/api/history check failed: {exc}")
        return False

    # 3. After-restart persistence check
    if after_restart:
        if len(history) > 0:
            record_pass(
                f"Persistence verified after restart ({len(history)} saved quote(s) intact)"
            )
        else:
            record_fail("Expected saved history items after restart, but history is empty")
        return passed

    # 4. Fetch quote(s) & verify duplicate prevention or friendly upstream error handling
    try:
        status1, res1 = request_json(f"{base}/api/quote/new", method="POST")
        if status1 == 200 and res1.get("ok") is True and isinstance(res1.get("quote"), dict):
            q1 = res1["quote"]
            hist1 = res1.get("history", [])
            assert_no_duplicate_texts(hist1)
            if any(item.get("text") == q1.get("text") for item in hist1):
                record_pass(
                    f"POST /api/quote/new saved/returned quote by {q1.get('author')}"
                )
            else:
                record_fail("Fetched quote was not found in returned history")

            # Second fetch to check duplicate prevention
            status2, res2 = request_json(f"{base}/api/quote/new", method="POST")
            if status2 == 200 and res2.get("ok") is True and isinstance(res2.get("quote"), dict):
                q2 = res2["quote"]
                hist2 = res2.get("history", [])
                assert_no_duplicate_texts(hist2)
                if q2.get("text") == q1.get("text"):
                    if res2.get("duplicate") is True:
                        record_pass("Duplicate quote detected cleanly without creating duplicate row")
                    else:
                        record_fail("Repeated quote did not set duplicate=true")
                else:
                    record_pass("Second quote fetch succeeded with no duplicate rows in history")
            else:
                record_fail(f"Second POST /api/quote/new failed unexpectedly: {status2} {res2}")
        else:
            # Upstream API failure / bad response mode
            err_msg = res1.get("error") or res1.get("message")
            hist_after_err = res1.get("history")
            if isinstance(err_msg, str) and err_msg.strip() and isinstance(hist_after_err, list):
                record_pass(
                    f"Upstream failure handled gracefully with friendly message: '{err_msg}'"
                )
                # Confirm /health still responds cleanly
                h_status, h_body = request_json(f"{base}/health")
                if h_status == 200 and h_body.get("status") == "ok":
                    record_pass("/health remains healthy after upstream error")
                else:
                    record_fail("/health did not return ok after upstream error")
            else:
                record_fail(
                    f"Upstream error response was not properly structured: status={status1}, body={res1}"
                )
    except Exception as exc:
        record_fail(f"POST /api/quote/new check failed: {exc}")

    return passed


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify Quote Generator with History endpoints and persistence."
    )
    parser.add_argument(
        "--base",
        default="http://127.0.0.1:5000",
        help="Base URL of the running Flask app (default: http://127.0.0.1:5000)",
    )
    parser.add_argument(
        "--after-restart",
        action="store_true",
        help="Verify that previously saved history items persisted across a server restart",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    ok = run_checks(args.base, args.after_restart)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
