"""Quote Generator with History - Flask backend."""

from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from flask import Flask, jsonify, send_from_directory

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "quotes.db"
DEFAULT_QUOTES_API = "https://dummyjson.com/quotes/random"
DEFAULT_TIMEOUT_SECONDS = 5.0

app = Flask(__name__, static_folder="static", static_url_path="/static")


def get_db_path() -> Path:
    """Return the SQLite database path."""
    env_path = os.environ.get("QUOTES_DB_PATH", "").strip()
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def get_quotes_api_url() -> str:
    """Return the configured upstream quotes API URL or the default."""
    return os.environ.get("QUOTES_API", "").strip() or DEFAULT_QUOTES_API


def get_request_timeout() -> float:
    """Return the upstream request timeout in seconds."""
    raw = os.environ.get("QUOTES_TIMEOUT", "").strip()
    if not raw:
        return DEFAULT_TIMEOUT_SECONDS
    try:
        value = float(raw)
        return value if value > 0 else DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the history table if it does not already exist."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL UNIQUE,
                author TEXT NOT NULL,
                fetched_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "text": row["text"],
        "author": row["author"],
        "fetched_at": row["fetched_at"],
    }


def get_history(limit: int = 10) -> list[dict[str, Any]]:
    """Return the most recent saved quotes ordered newest first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, text, author, fetched_at
            FROM history
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [_row_to_dict(row) for row in rows]


def fetch_quote() -> tuple[dict[str, str] | None, str | None]:
    """Fetch a single quote from the configured upstream QUOTES_API."""
    url = get_quotes_api_url()
    timeout = get_request_timeout()

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
    except requests.Timeout:
        return None, "The quote service timed out. Please try again in a moment."
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        return (
            None,
            f"The quote service returned an error (HTTP {status}). Your saved history is still available.",
        )
    except requests.RequestException:
        return (
            None,
            "Could not reach the quote service right now. Please check your connection or try again.",
        )

    try:
        payload = response.json()
    except ValueError:
        return (
            None,
            "The quote service returned invalid data (malformed JSON). Please try again.",
        )

    if not isinstance(payload, dict):
        return None, "The quote service returned an unexpected response format."

    raw_text = payload.get("quote") if "quote" in payload else payload.get("text")
    raw_author = payload.get("author")

    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, "The quote service response was missing quote text."

    author = (
        raw_author.strip()
        if isinstance(raw_author, str) and raw_author.strip()
        else "Unknown"
    )
    return {"text": raw_text.strip(), "author": author}, None


def save_quote(text: str, author: str) -> tuple[dict[str, Any], bool]:
    """Save a quote to SQLite, preventing duplicate quote text rows.

    Returns (saved_or_existing_quote_dict, is_duplicate).
    """
    fetched_at = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        try:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO history (text, author, fetched_at)
                VALUES (?, ?, ?)
                """,
                (text, author, fetched_at),
            )
            conn.commit()
            is_duplicate = cursor.rowcount == 0
        except sqlite3.IntegrityError:
            is_duplicate = True

        row = conn.execute(
            """
            SELECT id, text, author, fetched_at
            FROM history
            WHERE text = ?
            """,
            (text,),
        ).fetchone()

    return _row_to_dict(row), is_duplicate


@app.get("/")
def index() -> Any:
    """Serve the frontend single-page app."""
    return send_from_directory(app.static_folder, "index.html")


@app.get("/health")
def health() -> Any:
    """Health check endpoint."""
    return jsonify({"status": "ok"}), 200


@app.get("/api/history")
@app.get("/history")
def history_endpoint() -> Any:
    """Return the last 10 saved quotes."""
    items = get_history(limit=10)
    return jsonify({"history": items}), 200


@app.post("/api/quote/new")
@app.post("/quote")
def new_quote_endpoint() -> Any:
    """Fetch a new quote from upstream, save it if unique, and return history."""
    fetched, error_message = fetch_quote()
    if error_message or fetched is None:
        return (
            jsonify(
                {
                    "ok": False,
                    "quote": None,
                    "duplicate": False,
                    "error": error_message,
                    "message": error_message,
                    "history": get_history(limit=10),
                }
            ),
            502,
        )

    saved, is_duplicate = save_quote(fetched["text"], fetched["author"])
    status_message = (
        "This quote was already in your history (duplicate skipped)."
        if is_duplicate
        else "New quote saved to history."
    )

    return (
        jsonify(
            {
                "ok": True,
                "quote": saved,
                "duplicate": is_duplicate,
                "error": None,
                "message": status_message,
                "history": get_history(limit=10),
            }
        ),
        200,
    )


init_db()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
