"""Standalone mock Quotes API for local testing and failure simulation."""

from __future__ import annotations

import argparse
import itertools
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SAMPLE_QUOTES = [
    {
        "quote": "Simplicity is prerequisite for reliability.",
        "author": "Edsger W. Dijkstra",
    },
    {
        "quote": "Make it work, make it right, make it fast.",
        "author": "Kent Beck",
    },
    {
        "quote": "Programs must be written for people to read, and only incidentally for machines to execute.",
        "author": "Harold Abelson",
    },
    {
        "quote": "First, solve the problem. Then, write the code.",
        "author": "John Johnson",
    },
]


def make_handler(args: argparse.Namespace) -> type[BaseHTTPRequestHandler]:
    quote_cycle = itertools.cycle(SAMPLE_QUOTES)

    class MockQuotesHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if args.slow:
                time.sleep(args.delay)

            if args.fail:
                body = json.dumps({"error": "Simulated upstream failure"}).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if args.bad_json:
                body = b'{"quote": "Malformed JSON response without closing brace'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            payload = SAMPLE_QUOTES[0] if args.repeat else next(quote_cycle)
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *log_args: object) -> None:
            print(f"[mock-quotes-api] {self.address_string()} - {format % log_args}")

    return MockQuotesHandler


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mock Quotes API server for testing Quote Generator with History."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5055, help="Port to bind (default: 5055)")
    parser.add_argument("--fail", action="store_true", help="Return HTTP 500 error")
    parser.add_argument("--slow", action="store_true", help="Delay response past client timeout")
    parser.add_argument(
        "--delay",
        type=float,
        default=7.0,
        help="Delay in seconds when --slow is enabled (default: 7.0)",
    )
    parser.add_argument(
        "--repeat",
        action="store_true",
        help="Always return the same quote to test duplicate prevention",
    )
    parser.add_argument(
        "--bad-json",
        action="store_true",
        help="Return malformed JSON to test error handling",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args))
    mode_flags = [
        name
        for name, enabled in [
            ("fail", args.fail),
            ("slow", args.slow),
            ("repeat", args.repeat),
            ("bad-json", args.bad_json),
        ]
        if enabled
    ]
    mode = ", ".join(mode_flags) if mode_flags else "normal"
    print(f"Mock Quotes API listening on http://{args.host}:{args.port} (mode: {mode})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Mock Quotes API.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
