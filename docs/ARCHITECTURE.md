# PikSetu architecture

This document describes the design of PikSetu (पीकसेतू). Stage 1 is implemented: the scaffold, DB, seed, `GET /health` and runs intake (`POST /api/runs`, `GET /api/runs`, `GET /api/runs/{run_id}`, with `POST /api/runs/{run_id}/clarify` returning 501). SIE, matching, orchestration, booking and the UI described below are planned, not yet running code. Decisions marked "settled" are fixed for the hackathon.

## 1. Product framing

PikSetu is a **harvest-coordination agent with verified actions**, not a marketplace. A farmer sends a messy harvest note (text, photo or PDF) in Marathi or Hindi. The system extracts fields, matches synthetic buyers, transporters and storage, applies hard feasibility constraints, proposes one dispatch plan, waits for explicit human approval, then creates and reads back a **simulated** booking. It never matches real counterparties, moves money, sends messages externally or dispatches vehicles. The end state is a demonstrable, auditable workflow whose final action is verified against the approved plan.

Scope is deliberately narrow: one crop (tomato), one simulated collection centre (Shirur, Pune, Maharashtra), one language set (Marathi `mr`, Hindi `hi`, English `en` for internal labels). Audio is a post-core optional input.

## 2. Components and module layout

```
  Farmer input (text / image / PDF)
            |
            v
  FastAPI app.main ──> orchestration (deterministic state machine)
            |                |                |
            |                v                v
            |          domain (extract, match,      sie/ adapter
            |          feasibility, plan, guard)      |  SIE Serverless
            |                |                        |  (models only)
            |                v                        |
            |        SQLAlchemy 2.0 ── SQLite (seed-time embeddings cached)
            |                ^
            v                |
  Jinja2/HTMX review UI (matches, explanation, approve, verify)
```

Settled stack: Python 3.12, FastAPI, SQLAlchemy 2.0, SQLite first (clean data layer; Postgres later), Pydantic v2. One backend, one database, no microservices.

| Path | Responsibility |
|---|---|
| `app/main.py` | FastAPI app, middleware, health endpoints |
| `app/config.py` | Env-driven settings; model IDs, budgets, thresholds; never holds secrets in source |
| `app/db.py` | Engine/session factory, migrations helper |
| `app/models.py` | SQLAlchemy 2.0 ORM tables |
| `app/schemas.py` | Pydantic v2 request/response and extraction schemas |
| `app/api/` | HTTP routes: currently `health` (`GET /health`) and `runs` (intake/list/detail; clarify returns 501); review, approve, verify, trace view and dashboard planned |
| `app/sie/` | Planned (Stage 2): `SIEInference` protocol, real + fake clients, retry/billing adapter |
| `app/domain/` | Pure functions: currently `units.py`, `dates.py`; validation, matching, feasibility, net proceeds, plan, guard checks planned |
| `app/orchestration/` | Planned (Stage 4): state machine, transitions, clarification and trace emission |
| `app/seed/` | Synthetic centre, farmers, lots, buyers, transporters, storage, price book; precomputed embeddings planned for Stage 3 |
| `scripts/` | Currently `seed.py`; smoke test and demo scenario runner planned |
| `tests/` | Unit tests (fake SIE), integration tests, scenario tests |

## 3. Workflow state machine

`received → extracting → needs_clarification | matching → planning → pending_approval → approved → booking → booked → verified | held | rejected | failed`

| Transition | Guard / condition |
|---|---|
| `received → extracting` | Input persisted, language detected, input type supported |
| `extracting → needs_clarification` | Required field missing, ambiguous unit/date, OCR unreadable, NER contradicting extraction |
| `extracting → matching` | All required fields present and canonicalised (kg, INR, ISO date) |
| `matching → planning` | At least one buyer, transporter and storage candidate survives constraints |
| `matching → held` | No feasible candidate, guard fail, or SIE/billing error |
| `planning → pending_approval` | Plan produced, plan hash stored, guard passed deterministically + via Qwen3Guard |
| `pending_approval → approved` | Explicit human approval row with approver, timestamp, plan hash, decision, note |
| `pending_approval → rejected | held` | Explicit rejection, or approval timeout / changed plan hash |
| `approved → booking` | Approval hash equals current plan hash; idempotency key present |
| `booking → booked` | Simulated booking row committed in one DB transaction |
| `booked → verified` | Read-back diff shows all critical fields equal to approved plan |
| any → `failed` | Unhandled exception; trace records cause; no booking created |

Transitions are append-only events with guards; no controller may skip `pending_approval`.

## 4. Data model

| Table | Key columns / notes |
|---|---|
| `CollectionCentre` | id, name (`Shirur`), district, state, capacity, sim rate card id |
| `Farmer` | id, name, phone (synthetic), language, centre_id |
| `HarvestLot` | id, farmer_id, crop (`tomato`), quantity_kg (canonical), grade, harvest_date, reserve_price, lot hash |
| `Buyer` | id, name + aliases, demand_kg, max_price_per_kg, window, preferred_centre |
| `Transporter` | id, name, capacity_kg, rate_per_kg, max_km, window, vehicle type |
| `StorageFacility` | id, name, capacity_kg, rate_per_kg_per_day, cold_chain bool, distance_km |
| `PriceBook` | id, crop, grade, centre_id, date, price_per_kg as `Numeric(12,2)`; money always `Decimal`, never float |
| `CoordinationRun` | id, state, input_type, language, detected fields, plan JSON, plan hash, created/updated at |
| `TraceEvent` | id, run_id, step, status, model, latency_ms, input/output summary, credits, error code |
| `Booking` | id, run_id, idempotency key (unique), buyer/transporter/storage ids, qty_kg, price, costs, net, status |
| `Approval` | id, run_id, approver, timestamp, plan hash, decision, note |
| `GuardResult` | id, run_id, deterministic verdict, guard model verdict, categories, message hash |
| `SIEUsage` | id, run_id, model, primitive, status, latency, token estimates, `credits_debited`, request id |
| `RecordEmbedding` | id, record type, record id, model id, vector blob, revision; computed once at seed |

All quantities are stored canonically in kilograms; all money as `Numeric` / `Decimal`. Display units are a presentation concern only.

## 5. Deterministic vs model boundary

| Python owns (authoritative) | SIE model proposes (never authoritative) |
|---|---|
| Quantities, unit conversion, dates, prices, capacities, distances | Field values from OCR / extraction, with evidence |
| Price book lookup, net proceeds arithmetic, hard constraints | Candidate match relevance and rerank scores |
| Tie-breaking and final plan selection | Explanation text and farmer-facing phrasing |
| Required-field checklist, clarification questions | Action/grade classification with "not stated" option |
| Plan hash, approval check, idempotency, booking transaction, read-back diff | Guard verdict (advisory; deterministic rules can still block) |
| Which model is called, retries, budget guard | Nothing about feasibility |

A model never overrides feasibility. If a proposed value conflicts with Python-owned data, the run moves to clarification or hold. A number with no recognised unit yields `kg=None` / `ambiguous=True` and forces `needs_clarification`; quantities are never assumed to be kilograms.

## 6. SIE usage per step

| Step | Model / primitive | Output | Validation before use |
|---|---|---|---|
| 1. OCR (image / PDF) | `zai-org/GLM-OCR` or `docling` | Markdown text | Non-empty, script ratio plausible, page count ≤ 3 |
| 2. Structured extraction | `Qwen/Qwen3.8-27B-FP8` chat + JSON schema | Typed candidate fields | Schema validation, required fields, unit/date resolver |
| 3. NER evidence | `urchade/gliner_multi-v2.1` `extract` | Spans + scores | Span exists in source; contradiction → clarification |
| 4. Query embedding | `Qwen/Qwen3-Embedding-4B` `encode` | One vector | Dimension matches cached records |
| 5. Buyer / transporter / storage shortlist | Cosine over cached `RecordEmbedding` | Top ~10 each | Hard filters applied before scoring |
| 6. Rerank ×3 | `Qwen/Qwen3-Reranker-4B` `score` | Ranked candidates | Score threshold + margin band; evidence stored |
| 7. Farmer message | `Qwen/Qwen3.8-27B-FP8` chat | Text | Every number present in plan; no new IDs; script check |
| 8. Guard | `Qwen3Guard-Gen-4B` chat | `Safety:` / `Categories:` lines | Fail closed on anything but `Safe` |

## 7. Matching design

Three stages: (1) exact ID / alias lookup on normalised names and codes; (2) embedding shortlist against seed-time cached vectors, after hard filters; (3) rerank of each candidate category with explicit confidence and margin. Thresholds are **proposed starting values — verify at smoke time**: accept above a high rerank score, review in the close-margin band, reject below a low score. This mirrors the cookbook's `min_rerank_score: 0.50` / `close_margin: 0.10` (runbooks) and `low: 0.80` / `high: 0.97` (products), but our numeric values must be tuned on synthetic data and are not claimed as validated. Ambiguous middle cases go to a human, never to an automatic booking. Every match stores candidate id, score, margin and the evidence string.

## 8. Feasibility & net proceeds

```
gross      = qty_kg × agreed_price_per_kg
costs      = transport_quote + storage_quote + centre_fee   # from synthetic rate cards
net_proceeds = gross − costs
```

Hard constraints: buyer demand ≥ lot quantity; agreed price ≥ reserve price from `PriceBook`; transporter capacity ≥ quantity; storage capacity ≥ quantity; distance ≤ transporter max; pickup/delivery windows compatible; cold-chain requirement satisfied; all field values canonical and verified; approval present for booking.

Tie-breaking: highest net proceeds → earliest dispatch date → shortest distance → stable record id. Hold vs reject: hold for recoverable issues (missing info, ambiguous values, guard warning, transient SIE failure, budget ceiling); reject for infeasible economics or a conflict that the farmer explicitly declines. All reasons are stored on the run and shown in the trace.

## 9. Human approval, booking and verification

The plan is frozen into a canonical JSON blob and hashed (plan hash). Approval records approver, timestamp, plan hash, decision and note. No approval means no booking. Booking writes a simulated row inside one DB transaction keyed by an idempotency key (unique constraint), then reads the row back and diffs critical fields (buyer, transporter, storage, quantity, price, costs, net, date) against the approved plan. Status becomes `verified` only when every critical field matches; any mismatch, duplicate key or DB error leaves the run `held`/`failed` with a trace event. There are no payments, external calls or real dispatch side effects.

## 10. Guards

Deterministic checks run first: every number in the farmer message must exist in the plan; no new IDs; language/script consistency; no secrets or contact details. Then `Qwen3Guard-Gen-4B` returns `Safety: Safe|Controversial|Unsafe` plus categories. Severity ordering is block > review > allow. Anything less than `Safe`, or any deterministic failure, holds the run and sends no message. This is fail-closed by design.

## 11. Multilingual & multimodal

Language is detected from script (Devanagari → `mr` or `hi`, Latin → `en`; `mr`/`hi` split **verify at smoke time**). Text goes straight to extraction; images go through GLM-OCR; PDFs through docling (or capped per-page OCR for scans), with PaddleOCR-VL-1.5 as the Devanagari fallback. Generation uses the detected language. Output script is checked against input language before the guard and again deterministically. Unreadable or mixed-script input with unresolved values becomes `needs_clarification`.

## 12. Security & privacy

Secrets live only in `.env`; `SIE_API_KEY` must never appear in logs, traces, tracebacks or UI. Only synthetic farmers, buyers, transporters and facilities are seeded; no real phone numbers, payments or dispatch instructions. Log inputs/outputs as summaries, not raw full documents. Booking is simulated and local; no external side effects.

## 13. Tech stack and why

FastAPI for typed HTTP + review UI, Pydantic v2 for extraction schemas, SQLAlchemy 2.0 with SQLite for a clean data layer that can move to Postgres, and a thin SIE adapter so models can be swapped without touching domain code. Non-goals: real marketplace, payments, external messaging, multi-crop, multi-centre, audio in MVP, autonomous booking without approval, agents that choose their own steps.

## 14. Limitations

- No model quality measurement yet; thresholds and token/credit estimates are unverified.
- OCR quality on handwritten Devanagari is unknown; PikSetu may need to ask for typed text.
- Guard may false-positive on farm vocabulary in Marathi/Hindi; review queue must handle it.
- Single simulated centre and crop limit realism; demo scenarios are scripted.
- SQLite is adequate for the demo, not for concurrency or production.
- Model availability and `chat_completions` kwargs need confirmation against the installed SDK at smoke time.
- The final runtime **must call real SIE**, not the test fake, and must fail closed on any uncertainty. No successful end-to-end run has been performed at the time of writing.
