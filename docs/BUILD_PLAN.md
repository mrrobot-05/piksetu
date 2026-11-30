# PikSetu build plan

Ordered stages for a solo hackathon build (deadline 7 Dec 2026). Each stage has deliverables, acceptance criteria, PowerShell-friendly commands, a **proposed** SIE call budget, and dependencies. Budgets are ceilings for development, not measured costs; set the permanent per-run ceiling after the first smoke run from `credits_debited`.

## Stage 1 — Scaffold, config, data layer, seed (no SIE)

**Goal:** runnable app with synthetic data and tests, zero external calls.

**Deliverables:** `app/main.py`, `config.py`, `db.py`, `models.py`, `schemas.py`; `app/api/health.py` (`GET /health`) and `app/api/runs.py` (`POST /api/runs`, `GET /api/runs`, `GET /api/runs/{run_id}`, `POST /api/runs/{run_id}/clarify` → 501); `app/domain/{units,dates}.py`; `app/seed/` with one centre (Shirur), tomato crop, farmers, buyers, transporters, storage, price book; `scripts/seed.py`; `pyproject.toml` + `uv.lock` managed by `uv` (no `requirements.txt`); `tests/`.

**Acceptance:** app starts; health returns 200; seed is idempotent; money columns are `Numeric`, quantities kg; all seeded data synthetic; tests pass.

**Commands**
```powershell
uv sync --dev --python 3.12
uv run python scripts/seed.py --reset
uv run pytest -q
uv run uvicorn app.main:app --reload
curl.exe http://127.0.0.1:8000/health
```
Python 3.12 is uv-managed here (CPython 3.12.14); `py -3.12` is not available and the default `python` is 3.14.0 (`uv` 0.12.10). Dev dependencies are declared in both `[project.optional-dependencies].dev` and `[dependency-groups].dev` because `uv sync --dev` reads the latter.

**Status: done.** Evidence: `uv run pytest -q` → 26 passed; `uv run ruff check .` → clean; live `curl.exe http://127.0.0.1:8000/health` returned `status: ok`, `db: ok`, `sie: missing`. `uv run python scripts/seed.py --reset` prints centres 1, farmers 6, lots 8, buyers 8, transporters 5, storage 4, price rows 3; `sie-sdk==0.11.4` installed. Stage 1 makes no SIE call (`extracted` is empty) and has no booking/approval code yet.

**SIE budget:** 0. **Depends on:** nothing.

## Stage 2 — SIE adapter, OCR, extraction, multilingual smoke

**Goal:** one real SIE call chain with tiny inputs and full usage logging.

**First step:** run `GET /v1/models` and record which documented IDs exist (`glm-ocr`, `docling`, `Qwen3.8-27B-FP8`, `gliner_multi-v2.1`, `Qwen3-Embedding-4B`, `Qwen3-Reranker-4B`, `Qwen3Guard-Gen-4B`).

**Deliverables:** `app/sie/` protocol + real/fake clients; retries, `/v1/models` resolution, error classification, `SIEUsage` logging; image OCR (GLM-OCR), PDF docling path with 3-page cap, PaddleOCR-VL fallback; structured extraction + NER evidence pass; English/Marathi/Hindi samples.

**Acceptance:** smoke script uses **real SIE** with `SIE_API_KEY` from `.env`; structured fields validated against JSON schema; NER spans checked against source; every call has a `TraceEvent` and `SIEUsage` row; key never logged; model IDs confirmed against `GET /v1/models`; failure on unknown model / 402 is explicit.

**Commands**
```powershell
python -m scripts.smoke --input tests/data/tiny_mr.txt   # to create in Stage 2
python -m pytest -q tests/test_sie_adapter.py            # to create in Stage 2
```
**SIE budget:** ≤ 10 calls across tiny inputs. **Depends on:** Stage 1, API key, model availability check.

## Stage 3 — Matching, confidence, constraints, net proceeds

**Goal:** deterministic candidate selection with evidence.

**Deliverables:** seed-time `RecordEmbedding` cache; exact/alias lookup; cosine shortlist; per-category rerank; confidence and margin bands; hard constraints; net proceeds formula; tie-breaking; hold/reject reasons.

**Acceptance:** unit tests cover every constraint and tie-break with fake embeddings/reranks; no model call changes a price or capacity; ambiguous candidates route to review; net proceeds computed with `Decimal` only.

**Unit contract (from Stage 1):** `Quantity.kg` is `float | None`; a number with no recognised unit parses as `unit="unknown"`, `kg=None`, `ambiguous=True`, and the caller must ask a clarification question — quantities are never assumed to be kg. Thousands separators are normalised (`1,000 kg` → 1000 kg), and the number is anchored to a nearby unit (`2026-12-01: 500 kg` → 500 kg); maund remains ambiguous.

**Commands**
```powershell
python -m pytest -q tests/test_matching.py tests/test_feasibility.py
python -m scripts.seed --rebuild-embeddings
```
**SIE budget:** ≤ 40 calls (seed embeddings + rerank experiments). **Depends on:** Stage 2.

## Stage 4 — Orchestration, clarification, plan, approval, booking, verification, trace

**Goal:** complete state machine with verified simulated action.

**Deliverables:** transitions and guards; clarification generation; plan hash; approval row; simulated booking with idempotency key; read-back diff; `TraceEvent` for every step; deterministic guard + Qwen3Guard.

**Acceptance:** no booking without matching approval hash; duplicate booking attempt is a no-op; mismatched read-back never reaches `verified`; guard failure holds the run; all transitions replayable from trace.

**Commands**
```powershell
python -m pytest -q tests/test_orchestration.py tests/test_booking.py
curl.exe -X POST http://127.0.0.1:8000/runs/1/approve -H "Content-Type: application/json" -d '{"approver":"demo","decision":"approve"}'
curl.exe http://127.0.0.1:8000/runs/1/trace
```
Endpoints shown are the proposed local API shape, not verified external interfaces.

**SIE budget:** ≤ 60 calls across development runs (~8 per run). **Depends on:** Stages 2–3.

## Stage 5 — Minimal dashboard

**Goal:** a human can inspect and approve a run.

**Deliverables:** Jinja2 + vanilla JS or HTMX pages: input display, extracted fields with evidence, matches with scores, explanation, approve/reject buttons, booking verification result, trace view. No framework SPA, no auth beyond a demo login if needed.

**Acceptance:** a reviewer can see why each match was chosen, approve or reject, and see the verified booking or the hold reason; no raw API key or full document in the UI.

**Commands**
```powershell
python -m pytest -q tests/test_api.py
curl.exe http://127.0.0.1:8000/runs/1
```
**SIE budget:** ≤ 20 calls. **Depends on:** Stage 4.

## Stage 6 — Five scenarios, tests, guards, README, demo prep

**Goal:** repeatable demo.

**Scenarios:** (1) normal text run; (2) second language; (3) image input; (4) ambiguous quantity → clarification; (5) constraint violation → hold/rejection. Add guard false-positive case if time permits.

**Deliverables:** scenario fixtures and runner; updated README with setup, real-SIE smoke steps and honest limitations; final guard checks; demo script.

**Acceptance:** all five scenarios pass with the real client in a smoke run; fake client used in unit tests only; trace and usage complete for each run; no real payments, dispatches or external calls.

**Commands**
```powershell
python -m pytest -q
python -m scripts.demo --scenario all --real-sie
python -m scripts.report --last-five
```
**SIE budget:** ≤ 100 calls for the full scenario set; measure and record `credits_debited`.

**Depends on:** Stages 1–5.

## Definition of done

- All six stages complete; `pytest -q` green; app starts from a clean venv.
- Every run's trace shows the state transitions, model calls, latencies and credits.
- The demo completes five scenarios against **real SIE**, with the test fake used only in tests.
- No approval → no booking; no verified status without read-back match; fail closed on guard, cost, availability or ambiguity.
- README documents setup, synthetic-only data, known limitations and that the booking is simulated.

## First 3 next actions

1. Python 3.12 is already provided by uv (`uv sync --dev --python 3.12`); `py -3.12` is absent on this machine. Confirm `SIE_API_KEY`, then run `GET /v1/models` and record which documented model IDs actually exist.
2. Stage 1 is complete (26 tests pass, ruff clean, live `/health` ok); the next action is Stage 2 — the SIE adapter and real-SIE smoke test.
3. Implement the `app/sie/` protocol plus fake client first, then the real client for the Stage 2 tiny smoke test.
