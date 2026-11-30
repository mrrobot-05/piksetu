# SIE research notes for PikSetu

## 1. Scope & method

Inspected on 1 Dec 2026: `superlinked/cookbook` `main` (201 commits), the §10 docs pages, and recipe `recipe.py` / `rules.yaml` sources. All doc URLs were fetched and recipe folders confirmed. `sie-sdk==0.11.4` is now installed, but no recipe has been run, no inference call made and no latency or credits measured. Thus:

- Model IDs are *documented*, not confirmed available; check `GET /v1/models`.
- No price/credit figure is asserted; `result["request"]["credits_debited"]` is authoritative and must be measured.
- Stage 1 scaffold exists: `app/main.py`, `config.py`, `db.py`, `models.py`, `schemas.py`, `app/api/{health,runs}.py`, `app/domain/{units,dates}.py`, `app/seed/{data,seed}.py`, `scripts/seed.py`, `tests/`. `app/sie/` and orchestration remain planned (Stage 2/4); Stage 1 calls no SIE, so `extracted` is empty and no credits have been measured.

## 2. Verified SIE surface

SIE exposes four primitives: **Encode** (text/image → vectors), **Score** (rerank), **Extract** (entities / structured data), **Generate** (text). Code runs locally; inference on SIE Serverless, Cluster or Local. Serverless auth: `SIE_API_KEY` in root `.env`; `SIE_BASE_URL` optionally overrides the endpoint. Python 3.12+; `pip install sie-sdk`.

| Surface | Verified detail |
|---|---|
| Base URL | `https://api.superlinked.com` (Serverless) |
| Endpoints | `POST /v1/encode/:model`, `POST /v1/score/:model`, `POST /v1/extract/:model`, `POST /v1/generate/:model`, `GET /v1/models`, `GET /v1/models/:model`, `POST /v1/embeddings` (OpenAI-compatible), `POST /v1/chat/completions` (OpenAI-compatible), `POST /v1/rerank`, `POST /v1/audio/transcriptions`; health `/healthz`, `/readyz` |
| SDK constructor | `SIEClient(base_url=None, api_key=None, timeout_s=..., connect_timeout_s=..., read_timeout_s=...)`; omitting `base_url` reads `SIE_BASE_URL`, else uses Serverless when a key is present |
| Calls | `encode(model, items, *, output_types, instruction, output_dtype, is_query, options, gpu, wait_for_capacity=True, provision_timeout_s=None)`; `score(model, query: Item, items: list[Item], *, ...)`; `extract(model, items, *, labels, output_schema, instruction, options, gpu, wait_for_capacity=True, provision_timeout_s=None)`; `chat_completions(model, messages, *, max_completion_tokens, temperature, response_format, provision_timeout_s)`; `generate(model, prompt, *, max_new_tokens, temperature=None, ...)`; `list_models()` |
| `Item` fields | `id`, `text`, `images` (`{data, format}` / path / PIL), `document` (`{data, format}` for docling), `audio`, `video`, `metadata` |
| Errors | `SIEError`, `SIEConnectionError`, `RequestError`, `InputTooLongError`, `ServerError`, `ProvisioningError`, `ModelLoadingError`, `ModelLoadFailedError`, `ResourceExhaustedError` (SDK reference also lists `PoolError`, `LoraLoadingError`, `EstimateUnroutableError`) |
| Billing metadata | `result["request"]["credits_debited"]`, `request.usage`, `timing`; Serverless billing failures `402 INSUFFICIENT_CREDITS`, `402 KEY_SPEND_LIMIT_EXCEEDED` |

Cookbook error policy we adopt: 4xx (except rate limit / input-too-long) and permanent model-load failures are fatal; timeouts, 5xx, loading, rate limits and provisioning are transient. Cold starts return `503 PROVISIONING` with `Retry-After`. Prefer `ModelLoadFailedError.permanent`, `ProvisioningError.retry_after` and `RequestMetadata.served_by` over string matching.

The SDK reference emphasises `generate()` / `stream_generate()`; recipes use `chat_completions()`. **Verify at smoke time** that the installed SDK exposes it with those kwargs.

## 3. Model selection

| Capability | Chosen model | Why | Fallback | Reference |
|---|---|---|---|---|
| Image / page OCR (Marathi, Hindi) | `zai-org/GLM-OCR` | Documented high-quality multilingual image→Markdown; `entities[0].text` | `lightonai/LightOnOCR-3-4B` (quality unverified) | OCR docs; retail shelf recipe uses GLM-OCR |
| PDF → Markdown | `docling` | Multi-page PDF/DOCX/HTML via `Item(document={"data": bytes, "format": "pdf"})`; `data.markdown`; `options={"profile":"ocr"}` for scans | GLM-OCR per rendered page (cap 3) | OCR docs; legal contract recipe |
| Devanagari OCR fallback | `zai-org/GLM-OCR` (primary), `lightonai/LightOnOCR-3-4B` (secondary, quality unverified) | Live listing confirmed `PaddlePaddle/PaddleOCR-VL-1.5` is absent on this account (§11); Devanagari quality of the available models is unverified | Fail closed → `needs_clarification` | §11 verified listing; OCR docs |
| Structured extraction | `Qwen/Qwen3.8-27B-FP8` via chat + strict JSON schema | One call per run; JSON schema keeps Python authoritative | Deterministic template extraction | `match_products_to_catalog` uses this model with strict JSON |
| Multilingual NER evidence | `urchade/gliner_multi-v2.1` | Multilingual zero-shot NER, 100+ languages, `labels`; span evidence | `fastino/gliner2-large-v1` (English-only) | Extract docs / model catalog |
| Classification / decide | `fastino/GLiNER2.5-Decide` | Per-label probabilities via `type: choice` + criteria; explicit "not stated" option | Deterministic keyword rules | manufacturing work-order recipe |
| Embeddings | `Qwen/Qwen3-Embedding-4B` | Multilingual, 100+ languages; one query encode per run | `BAAI/bge-m3` (multilingual dense+sparse) or `Qwen/Qwen3-Embedding-0.6B` (fast) | Encode docs; SRE recipe |
| Reranking | `Qwen/Qwen3-Reranker-4B` | One `score` call per candidate set; explicit scores | `BAAI/bge-reranker-v2-m3` (multilingual) | Score docs; SRE / ecommerce recipes |
| Generation (farmer message) | `Qwen/Qwen3.8-27B-FP8` | Verified chat-completions model with JSON-schema / image support | Pre-approved static phrasing templates, no call | ecommerce product-match recipe |
| Guard | `Qwen3Guard-Gen-4B` | Chat guard returning `Safety: Safe|Controversial|Unsafe` and `Categories: ...` | Fail closed: hold, send no message | security prompt-screening recipe |

**Conflict resolved (§11):** both `lightonai/LightOnOCR-3-4B` and `lightonai/LightOnOCR-2-1B` are available on this account. `PaddlePaddle/PaddleOCR-VL-1.5` is not on this account, so the real Devanagari fallback is `zai-org/GLM-OCR` (primary) / `lightonai/LightOnOCR-3-4B` (secondary, quality unverified). Verify OCR quality on actual Marathi/Hindi images at smoke time.

## 4. Recipe references

| Recipe | What it does | What we adapt | What we deliberately do not copy | Link |
|---|---|---|---|---|
| `personal/turn_messages_into_actions` | Photo→Markdown, Decide over action types, GLiNER2 fields, Python resolves dates/amounts and emits **proposals** (`checks_passed / question / matches_existing / no_action`) | Proposal-only output, statuses, deterministic date/quantity resolution, small-specialist-model split | Audio/Parakeet, calendar/contacts/payees reconciliation, billing checks | [repo](https://github.com/superlinked/cookbook/tree/main/personal/turn_messages_into_actions) |
| `healthcare/process_faxed_referrals` | OCR per PDF page (pypdfium2, 200 dpi, max edge 2048 px), windowed GLiNER2 extraction (180 words/30 overlap), Python format and conflict checks, statuses `checks_passed / missing_info / review` | OCR → windowed extraction → deterministic validation → missing-field questions | Patient/provider lookups, NPI Luhn and phone-format rules, 48-call scale | [repo](https://github.com/superlinked/cookbook/tree/main/healthcare/process_faxed_referrals) |
| `sre/match_alerts_to_runbooks` | One embed call for all alerts, cosine clustering, one `score` per group, thresholds `min_rerank_score: 0.50`, `close_margin: 0.10`, explicit review band | Embed once, rerank candidates, confidence + margin, `runbooks_close`-style review band | Alert-specific clustering and runbook corpus | [repo](https://github.com/superlinked/cookbook/tree/main/sre/match_alerts_to_runbooks) |
| `ecommerce/match_products_to_catalog` | Exact identifiers first, image+title embeddings, thresholds `low: 0.80` / `high: 0.97`, attribute conflicts, vision judge only on unsure pairs; statuses `same_identifier / likely_same_product / likely_variant / different / review` | Exact/alias lookup → embeddings → rerank → ambiguous middle reviewed; Python owns the decision | SigLIP embeddings (no product photos), 27B judge per ambiguous pair | [repo](https://github.com/superlinked/cookbook/tree/main/ecommerce/match_products_to_catalog) |
| `security/screen_assistant_prompts` | Regex secrets blocked before any model call, screenshot OCR, injection markers, Qwen3Guard verdict, most severe of block > review > allow | Fail-closed guard, pre-model deterministic block, severity ordering | Copilot/screenshot threat model | [repo](https://github.com/superlinked/cookbook/tree/main/security/screen_assistant_prompts) |
| `manufacturing/fill_work_order_from_notes` | Decide picklists with code/label/description + `null` "not stated", GLiNER2 fields, required-field checklist, `min_code_score: 0.50`, `min_code_margin: 0.15` | "Not stated" option, required fields, score/margin thresholds for codes (grade, packaging) | Work-order codes and CMMS domain rules | [repo](https://github.com/superlinked/cookbook/tree/main/manufacturing/fill_work_order_from_notes) |

## 5. Integration approach

All SIE access goes through `app/sie/`: a `SIEInference` protocol (`ocr`, `extract_structured`, `extract_entities`, `embed_query`, `rerank`, `generate`, `guard`). `RealSIEClient` wraps `sie_sdk.SIEClient` and is built **only at runtime** from `.env`; `FakeSIEClient` returns fixtures **only in tests**. Domain code never imports `sie_sdk`. The adapter:

- resolves model IDs from `GET /v1/models` once at startup; unknown configured ID → fail-closed;
- applies timeouts and ≤3 retries with `Retry-After` for `503 PROVISIONING`; exhaustion → clarification/`held`, never a booking;
- writes one `SIEUsage` row per call (model, primitive, latency, status, token estimates, `credits_debited`); never logs the key or raw input;
- classifies errors per §2; billing 402 → `held` with an operator-visible reason.

## 6. Expected SIE calls per run

Token figures are **unverified estimates**; `credits_debited` is authoritative.

| Input | Calls | Rough tokens (estimate) |
|---|---|---|
| Text only | 8: 1 structured extraction (Qwen3.8-27B-FP8 chat + JSON schema), 1 NER evidence pass (gliner_multi-v2.1), 1 query embed (Qwen3-Embedding-4B), 3 reranks (buyers / transporters / storage, Qwen3-Reranker-4B, ~10 candidates each), 1 farmer-facing generation, 1 guard | ~0.3–0.6k in / ~0.2k out extraction; ~0.3–0.6k NER; ~0.1–0.3k embed; ~1–3k per rerank; ~0.4–0.8k generation; ~0.3–0.7k guard |
| Image (per image) | +1 GLM-OCR | ~1–2k Markdown out (page-dependent) |
| PDF (MVP cap 3 pages) | +1 docling call, or +1 GLM-OCR per rendered page (≤3) | ~1–2k Markdown per page |

Catalogue embeddings are computed once at seed and cached in `RecordEmbedding` (zero per-run calls). The query embed is one call; rerank batches candidates per category. Measure on the first smoke run.

## 7. Credit-conscious strategy

1. Precompute/cache reference embeddings at seed; never re-embed the catalogue per run.
2. One extraction per run; no re-extraction on approval or verification.
3. Batch rerank candidates per category; cap at ~10 (verify quality at smoke time).
4. Cap OCR at 3 PDF pages; prefer one docling call when quality is equal.
5. No polling loops; rely on SDK retries and `Retry-After`.
6. Log every call with `credits_debited`; a hard config budget aborts runs above the ceiling (set from the first smoke measurement).

## 8. Risks & fallbacks

| Risk | Fallback | Fail-closed rule |
|---|---|---|
| Devanagari OCR quality | `lightonai/LightOnOCR-3-4B` (quality unverified); if still low, ask for typed text | No extracted field from unreadable script; `needs_clarification` |
| GLiNER2 language coverage | English-only GLiNER2 for `en`; NER evidence optional for `mr`/`hi` | Missing evidence → field unverified, not used for planning |
| Model availability / drift | `/v1/models` resolution + documented fallbacks | Unknown required model → startup/runtime hold |
| Cold starts / rate limits | Bounded retry with `Retry-After` | Exhausted → `held`, no booking |
| Guard false positives | Human review queue | `Controversial`/`Unsafe` → hold, no message sent |
| Cost overrun | Budget guard, cached embeddings, caps | Ceiling reached → `held` with reason |
| Poor PDF scans | Alternate OCR path; ask for photo/text | Unreadable page → clarification |
| Ambiguous units/dates | Python resolver; no unit → `kg=None` | Missing unit → `needs_clarification` (never assume kg); maund stays ambiguous |
| Privacy | Synthetic data only; redacted logs | Real personal data in input → hold |

## 9. Verification checklist

| Item | Status |
|---|---|
| Four primitives, endpoint paths, base URL, `SIE_API_KEY` | Verified from docs |
| SDK constructor, `encode`/`score`/`extract`/`generate`/`list_models`, `Item` fields, error classes | Verified from SDK reference |
| `chat_completions` exact kwargs in installed SDK | **To verify at smoke time** |
| Exact model IDs available on our account | Verified 1 Dec 2026: 54 models listed (§11); 12/13 candidates present |
| JSON schema shape accepted by extraction call | **To verify at smoke time** |
| Guard answer lines (`Safety: ...`, `Categories: ...`) | Verified in cookbook; verify on our call |
| `credits_debited` / usage present in responses | Verified in SDK reference; measure values at smoke |
| Real runtime call to SIE (not fake client) | Required; not yet done |

## 11. Verified model availability (Phase 2A)

Live `GET /v1/models` via `sie_sdk.SIEClient.list_models()` against `https://api.superlinked.com` at **2026-11-30T19:50:36Z** (UTC; local date 1 Dec 2026). This is a **listing request only** — no inference call was made (no encode/score/extract/generate/chat), no model was loaded, and **no credits were measured or spent**. Full raw-normalised payload: `reports/sie_models.json` (safe to commit; contains no key). Reproduce with `uv run python scripts/check_sie_models.py --print-all`.

**Total model count: 54.** All 54 report `state: available` and `loaded: false` (not resident; cold-start behaviour is untested). The listing exposes `inputs`, `outputs`, `dims`, `capabilities` (incl. `grammar`, `guard`), `profiles`, sequence lengths and `description`; `description`/`release_date` are empty for almost every entry, so capabilities below are quoted only from fields the listing actually carries.

| Candidate | Present | Actual ID used | Capabilities/tasks exposed by listing | Notes |
|---|---|---|---|---|
| `zai-org/GLM-OCR` | present | `zai-org/GLM-OCR` | `inputs=[image]`, `outputs=[json]`, max_seq 16384, profiles `default`/`transformers` | Image→JSON OCR. Matches §3 choice. |
| `docling` | present | `docling` | `inputs=[image, document]`, `outputs=[json]`, profiles `default`/`ocr` | PDF/document path. `docling:ocr` is also a separate listed ID. |
| `Qwen/Qwen3.8-27B-FP8` | present | `Qwen/Qwen3.8-27B-FP8` | `inputs=[text, image]`, `outputs=[tokens]`, `capabilities.grammar=[json_schema, regex]`, `streaming=true`, `tools=true`, context 8192 / max_out 4096, 13 profiles | Listing advertises `json_schema`; whether our exact schema is accepted still needs an inference call. |
| `urchade/gliner_multi-v2.1` | present | `urchade/gliner_multi-v2.1` | `inputs=[text]`, `outputs=[json]`, max_seq **384** | Short window: windowing needed for NER evidence (cf. §4 faxed-referrals recipe). |
| `Qwen/Qwen3-Embedding-4B` | present | `Qwen/Qwen3-Embedding-4B` | `inputs=[text]`, `outputs=[dense]`, `dims.dense=2560`, max_seq 32768, profiles `default`/`flash` | Query + catalogue embedding. |
| `Qwen/Qwen3-Reranker-4B` | present | `Qwen/Qwen3-Reranker-4B` | `inputs=[text]`, `outputs=[score]`, max_seq 32768, profiles `default`/`fast` | Rerank. `Qwen/Qwen3-Reranker-0.6B` and `Qwen/Qwen3-VL-Reranker-2B` are also listed. |
| `Qwen/Qwen3Guard-Gen-4B` | present | `Qwen/Qwen3Guard-Gen-4B` | `inputs=[text]`, `outputs=[tokens]`, `capabilities.guard=true`, `streaming=true`, context 32768 / max_out 128 | Guard flag confirmed by listing; answer-line format still unverified. |
| `lightonai/LightOnOCR-3-4B` | present | `lightonai/LightOnOCR-3-4B` | `inputs=[image]`, `outputs=[json]`, max_seq 24576, profiles `default`/`markdown`/`transformers` | Cookbook ID **does** exist here; the §3 caution was unfounded. `...-3-4B:markdown` is a separate listed ID. |
| `lightonai/LightOnOCR-2-1B` | present | `lightonai/LightOnOCR-2-1B` | `inputs=[image]`, `outputs=[json]`, max_seq 16384, profiles `default`/`transformers` | Docs ID also exists. Both 3-4B and 2-1B are live — the "conflict" is resolved in favour of both being available. |
| `PaddlePaddle/PaddleOCR-VL-1.5` | **absent** | none — no near ID in the listing | n/a | No `paddle*` model and no substring/token match exists, so the script suggests no fallback. Chosen real substitute for page OCR: `zai-org/GLM-OCR` (primary) or `docling:ocr` / `lightonai/LightOnOCR-3-4B`. Devanagari-specific quality remains unverified. |
| `fastino/gliner2-large-v1` | present | `fastino/gliner2-large-v1` | `inputs=[text]`, `outputs=[json]`, max_seq 512 | English NER fallback as planned. |
| `fastino/GLiNER2.5-Decide` | present | `fastino/GLiNER2.5-Decide` | `inputs=[text]`, `outputs=[json]`, max_seq 512; description: English typed-decision classifier answering `noul`/`choice`/`score` in one pass | Only listed model with a non-empty `description` (`release_date=2026-09-24`). |
| `google/siglip-so400m-patch14-384` | present | `google/siglip-so400m-patch14-384` | `inputs=[text, image]`, `outputs=[dense]`, `dims.dense=1152`, max_seq 64 | Image+text embeddings; not needed for text-only runs. |

**Drift from research:** (1) the LightOnOCR 3-4B vs 2-1B conflict is moot — both IDs are available; (2) `PaddlePaddle/PaddleOCR-VL-1.5`, the documented Devanagari fallback, is **not** available on this account and must be replaced by one of the listed OCR models above. Everything else in the §3 shortlist resolves to an available ID. Other listed models that could serve as fallbacks: `BAAI/bge-m3` (dense 1024 + sparse + multivector + score), `Qwen/Qwen3-Reranker-0.6B`, `ibm-granite/granite-guardian-3.0-2b` (`guard=true`), `fastino/gliguard-LLMGuardrails-300M`, `fastino/gliner2-base-v1`, `Qwen/Qwen3.5-4B` (`grammar=[json_schema, regex]`).

**Still unverified (requires inference calls, deliberately not made here):** whether any listed model accepts our exact JSON schema and returns the expected shapes; GLM-OCR page→Markdown quality for Marathi/Hindi; Devanagari quality of the substitute OCR model; the guard's `Safety:` / `Categories:` answer lines; actual `credits_debited` and cold-start/provisioning behaviour. No credit figure is measured or asserted.

## 12. Sources

- Cookbook repository: https://github.com/superlinked/cookbook
- Recipes: [turn messages into actions](https://github.com/superlinked/cookbook/tree/main/personal/turn_messages_into_actions), [faxed referrals](https://github.com/superlinked/cookbook/tree/main/healthcare/process_faxed_referrals), [alerts → runbooks](https://github.com/superlinked/cookbook/tree/main/sre/match_alerts_to_runbooks), [products → catalog](https://github.com/superlinked/cookbook/tree/main/ecommerce/match_products_to_catalog), [screen assistant prompts](https://github.com/superlinked/cookbook/tree/main/security/screen_assistant_prompts), [work orders from notes](https://github.com/superlinked/cookbook/tree/main/manufacturing/fill_work_order_from_notes)
- Docs: [Quickstart](https://superlinked.com/docs/quickstart), [SIE Serverless quickstart](https://superlinked.com/docs/cloud/quickstart), [HTTP API reference](https://superlinked.com/docs/reference/api), [Python SDK reference](https://superlinked.com/docs/reference/sdk), [Extract](https://superlinked.com/docs/extract), [OCR](https://superlinked.com/docs/extract/ocr), [Choosing a Model](https://superlinked.com/docs/choosing), [Score](https://superlinked.com/docs/score), [Encode](https://superlinked.com/docs/encode)
