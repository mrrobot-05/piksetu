# PikSetu (पीकसेतू)

## What it is

PikSetu is a **coordination agent** for tomato harvests: it is being built to turn a
farmer's message (text, image or PDF) into matched buyers, transport, storage and a
verified dispatch plan, with human approval before any booking. It is **not a
marketplace** and it does not place orders on its own.

## Current status — Stage 1 only

Stage 1 is a scaffold: FastAPI app, SQLAlchemy data layer, synthetic reference data,
health endpoint and basic tests.

- **SIE is not wired yet.** `/health` reports `sie: "missing"` or `"configured"` from
  local environment variables only; it never calls SIE and never spends credits.
- **No extraction, matching, clarification, guard, approval or booking is implemented.**
  `POST /api/runs` only stores the raw text plus a `received` trace event.
- Guard results, approvals, bookings and SIE usage tables exist in the schema but stay
  empty until later stages.

## Stack

Python 3.12+, FastAPI, SQLAlchemy 2.0, Pydantic v2, pydantic-settings, SQLite (dev),
pytest, ruff. The SIE SDK is declared as a dependency for Stage 2 but is not imported
anywhere in Stage 1.

## Setup

Prefer `uv`:

```powershell
uv sync --dev --python 3.12
```

If `uv` is unavailable:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

`uv run ...` commands below assume the uv path; replace with
`.\.venv\Scripts\python -m ...` if you used venv.

## Environment

Copy `.env.example` to `.env` and edit as needed:

```powershell
Copy-Item .env.example .env
```

Key variables: `APP_ENV`, `DATABASE_URL`, `SIE_API_KEY`, `SIE_BASE_URL`, `SIE_ENABLED`,
`SIE_TIMEOUT_S`, `MAX_UPLOAD_MB`, `LOG_LEVEL`. Nothing defaults to a real credential;
SIE is considered configured only when a key is present or a non-default base URL is set.

## Run

```powershell
uv run uvicorn app.main:app --reload --port 8000
```

Tables are created on startup for the MVP; proper migrations come later.

## Seed

```powershell
uv run python scripts/seed.py --reset
```

The seeder is idempotent: without `--reset`, rows are inserted only when their ID is
missing. Data is entirely synthetic (one Shirur, Pune centre).

## Test

```powershell
uv run pytest -q
uv run ruff check .
```

Tests use a temporary SQLite database and never make network calls.

## API endpoints

| Method | Path | Behaviour |
| --- | --- | --- |
| GET | `/` | name, version, docs and health links |
| GET | `/health` | DB check (`SELECT 1`), local SIE config check, version, time |
| POST | `/api/runs` | store a text run (`status="received"`) + trace seq 1; 201 |
| GET | `/api/runs` | newest 50 runs |
| GET | `/api/runs/{run_id}` | run detail with trace events |
| POST | `/api/runs/{run_id}/clarify` | 501 — Stage 4 placeholder, intentionally not implemented |

## Data model summary

- Reference tables: `collection_centres`, `farmers`, `harvest_lots`, `buyers`,
  `transporters`, `storage_facilities`, `price_book`.
- Workflow tables: `coordination_runs`, `trace_events`, `bookings`, `approvals`,
  `guard_results`, `sie_usage`, `record_embeddings`.
- Money uses `Numeric(12, 2)` / `Decimal`; quantities use `Numeric(12, 3)` kg;
  timestamps are timezone-aware UTC; JSON columns hold extracted/matched/guard payloads.

## Limitations

- Synthetic data only; bookings are not implemented yet (the eventual booking will be
  simulated). No real buyer or transporter is contacted.
- No payments, no real dispatches, no image/PDF upload processing.
- No SIE integration yet; no extraction or SIE credit accounting.
- SQLite for local development; not intended for production concurrency.
- No database migrations yet (`create_all` on startup).

## Next step

Stage 2: integrate the SIE SDK behind an explicit adapter — extraction with trace
events and `SIEUsage` rows, alias-aware matching, guard checks — and keep all failures
honest (no fabricated SIE success responses).
