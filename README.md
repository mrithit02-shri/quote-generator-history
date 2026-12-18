# Quote Generator with History

A Flask + SQLite web application that fetches random quotes from a configurable external API, saves unique quotes to SQLite (`quotes.db`), prevents duplicate entries at the database level, and displays the 10 most recent quotes in a clean, responsive UI.

Repository: [https://github.com/mrithit02-shri/quote-generator-history](https://github.com/mrithit02-shri/quote-generator-history)

## Features

- **Backend-only API fetching**: Only the Flask server calls `QUOTES_API` (defaulting to `https://dummyjson.com/quotes/random`) with a 5-second timeout.
- **Resilient error handling**: Network errors, timeouts, HTTP errors, and malformed JSON return clean JSON responses with friendly messages without crashing the app or losing saved history.
- **SQLite persistence & deduplication**: Stores quotes in `quotes.db` (`history` table) with a `UNIQUE` constraint on `text` and `INSERT OR IGNORE` handling.
- **Responsive frontend**: Displays the current quote, duplicate notice when a quote is already saved, a friendly status/error banner, and the last 10 saved quotes.
- **Local testing tools**: Includes `mock_quotes_api.py` (with failure, slow, repeat, and bad-JSON simulation flags) and zero-dependency `check_quotes.py`.

## Setup (Windows PowerShell)

1. Create and activate a virtual environment:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Run the application (default port `5000`):

```powershell
python app.py
```

Or customize `QUOTES_API` and `PORT`:

```powershell
$env:QUOTES_API="http://127.0.0.1:5055"
$env:PORT="5001"; python app.py
```

Then open `http://127.0.0.1:5000` (or `http://127.0.0.1:5001`) in your browser.

## API Routes

| Method | Route | Description |
| --- | --- | --- |
| `GET` | `/` | Serves the frontend (`static/index.html`) |
| `GET` | `/health` | Health check returning `200` `{"status": "ok"}` |
| `GET` | `/api/history` (alias `/history`) | Returns the last 10 saved quotes (`ORDER BY id DESC LIMIT 10`) |
| `POST` | `/api/quote/new` (alias `/quote`) | Fetches a quote from `QUOTES_API`, saves if unique, and returns quote + `duplicate` flag + updated history |

## Testing & Verification

### 1. Mock Quotes API (`mock_quotes_api.py`)

Run the standalone mock API on `http://127.0.0.1:5055`:

```powershell
# Normal mode (cycles sample quotes)
python mock_quotes_api.py

# Test duplicate prevention (always returns the same quote)
python mock_quotes_api.py --repeat

# Test upstream HTTP 500 failure
python mock_quotes_api.py --fail

# Test timeout handling (delays 7s past the 5s client timeout)
python mock_quotes_api.py --slow

# Test malformed JSON handling
python mock_quotes_api.py --bad-json
```

Point the Flask app at the mock API in another terminal:

```powershell
$env:QUOTES_API="http://127.0.0.1:5055"
python app.py
```

### 2. Zero-Dependency Verification (`check_quotes.py`)

Run against the live Flask server:

```powershell
python check_quotes.py --base http://127.0.0.1:5000
```

Verify persistence across a server restart:

1. Run `python check_quotes.py --base http://127.0.0.1:5000`.
2. Stop (`Ctrl+C`) and restart `python app.py`.
3. Run:

```powershell
python check_quotes.py --base http://127.0.0.1:5000 --after-restart
```

## Screenshot

<img width="1365" height="606" alt="image" src="https://github.com/user-attachments/assets/edd6634e-748f-4bef-a518-94adfc62426d" />


![Quote Generator with History](screenshots/app.png)
