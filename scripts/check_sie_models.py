"""Verify SIE connectivity and list the models available on our account.

This script performs a single ``GET /v1/models`` request. It makes **no**
inference call (no encode/score/extract/generate/chat) and spends no credits.
Run it with:

    uv run python scripts/check_sie_models.py --print-all
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import re
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import settings, sie_configured

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# The candidate IDs researched in docs/SIE_RESEARCH.md. Matching is exact and
# case-sensitive against the IDs returned by GET /v1/models.
CANDIDATE_IDS: tuple[str, ...] = (
    "zai-org/GLM-OCR",
    "docling",
    "Qwen/Qwen3.8-27B-FP8",
    "urchade/gliner_multi-v2.1",
    "Qwen/Qwen3-Embedding-4B",
    "Qwen/Qwen3-Reranker-4B",
    "Qwen/Qwen3Guard-Gen-4B",
    "lightonai/LightOnOCR-3-4B",
    "lightonai/LightOnOCR-2-1B",
    "PaddlePaddle/PaddleOCR-VL-1.5",
    "fastino/gliner2-large-v1",
    "fastino/GLiNER2.5-Decide",
    "google/siglip-so400m-patch14-384",
)

# Fields we are willing to copy into the committable JSON report. This keeps
# arbitrary SDK internals (and anything credential-like) out of the report.
_SAFE_FIELDS: tuple[str, ...] = (
    "id",
    "name",
    "tasks",
    "capabilities",
    "modalities",
    "description",
    "inputs",
    "outputs",
    "dims",
    "state",
    "loaded",
    "revision",
    "aliases",
    "release_date",
    "context_length",
    "max_sequence_length",
    "max_output_tokens",
    "last_error",
    "profiles",
    "routing",
    "pending_generation",
    "lora_adapters",
)

_MISSING = object()


def redact_secret(text: Any, secret: Any) -> str:
    """Return ``text`` as a string with every occurrence of ``secret`` removed.

    An empty secret is a no-op (replacing "" would corrupt the whole string).
    """
    rendered = str(text)
    token = str(secret) if secret else ""
    if not token:
        return rendered
    return rendered.replace(token, "[redacted]")


def _json_safe(value: Any) -> Any:
    """Coerce a value into something json.dumps can serialise."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _json_safe(dataclasses.asdict(value))
    return str(value)


def normalize_model(raw: Any) -> dict[str, Any]:
    """Normalise one model entry (dict, pydantic-style, dataclass or object).

    The installed SDK's ``ModelInfo`` is a TypedDict whose identifier key is
    ``name`` (not ``id``), so we mirror it into an ``id`` key. Both keys are
    preserved in the result.
    """
    if isinstance(raw, Mapping):
        data: dict[str, Any] = dict(raw)
    elif callable(getattr(raw, "model_dump", None)):
        data = dict(raw.model_dump())
    elif dataclasses.is_dataclass(raw) and not isinstance(raw, type):
        data = dataclasses.asdict(raw)
    elif isinstance(raw, str):
        data = {"id": raw}
    else:
        data = {}
        for field in _SAFE_FIELDS:
            value = getattr(raw, field, _MISSING)
            if value is not _MISSING:
                data[field] = value

    normalized = {str(key): _json_safe(value) for key, value in data.items()}
    identifier = normalized.get("id") or normalized.get("name") or ""
    normalized["id"] = identifier if isinstance(identifier, str) else str(identifier)
    return normalized


def normalize_models(raw: Any) -> list[dict[str, Any]]:
    """Normalise the ``list_models()`` payload into a list of model dicts."""
    if isinstance(raw, Mapping) and "models" in raw:
        raw = raw["models"]
    if raw is None:
        return []
    if isinstance(raw, (str, bytes)) or not isinstance(raw, Iterable):
        raw = [raw]
    return [normalize_model(item) for item in raw]


def shortlist(
    models: list[dict[str, Any]], candidate_ids: Iterable[str] = CANDIDATE_IDS
) -> dict[str, dict[str, Any]]:
    """Map each candidate ID to exact (case-sensitive) presence and metadata."""
    by_id = {model["id"]: model for model in models}
    result: dict[str, dict[str, Any]] = {}
    for candidate_id in candidate_ids:
        matched = by_id.get(candidate_id)
        result[candidate_id] = {"present": matched is not None, "matched": matched}
    return result


def _last_segment(model_id: str) -> str:
    return model_id.rsplit("/", 1)[-1].lower()


def _tokens(segment: str) -> set[str]:
    return {part for part in re.split(r"[^a-z0-9]+", segment) if len(part) > 2}


def nearest_matches(
    candidate_id: str, models: list[dict[str, Any]], limit: int = 5
) -> list[str]:
    """Suggest actual model IDs whose last path segment resembles a candidate.

    Primary rule: case-insensitive substring (in either direction) on the last
    ``/``-separated segment. Fallback: shared alphanumeric tokens, so e.g.
    ``LightOnOCR-3-4B`` can suggest ``LightOnOCR-2-1B``.
    """
    candidate_segment = _last_segment(candidate_id)
    candidate_tokens = _tokens(candidate_segment)
    scored: list[tuple[int, str]] = []

    for model in models:
        model_id = model["id"] if isinstance(model, Mapping) else str(model)
        segment = _last_segment(model_id)
        if not segment:
            continue
        if candidate_segment in segment or segment in candidate_segment:
            score = 2
        else:
            score = len(candidate_tokens & _tokens(segment))
        if score:
            scored.append((score, model_id))

    scored.sort(key=lambda pair: (-pair[0], pair[1].lower()))
    return [model_id for _, model_id in scored[:limit]]


def real_client_factory(*, api_key: str, base_url: str, timeout_s: float):
    """Build the real SDK client. Imported lazily so tests never touch it."""
    from sie_sdk import SIEClient

    return SIEClient(api_key=api_key, base_url=base_url, timeout_s=timeout_s)


def main(argv: list[str] | None = None, client_factory: Any = None) -> int:
    """Run the model listing check. Returns 0/2/3 (see module docstring)."""
    parser = argparse.ArgumentParser(description="List available SIE models (GET /v1/models only)")
    parser.add_argument(
        "--json-out",
        default="reports/sie_models.json",
        help="path for the JSON report (default: reports/sie_models.json)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="per-attempt timeout in seconds (default: settings.sie_timeout_s)",
    )
    parser.add_argument("--print-all", action="store_true", help="also print every model id")
    parser.add_argument("--no-write", action="store_true", help="do not write the JSON report")
    args = parser.parse_args(argv)

    secret = settings.sie_api_key or ""
    base_url = settings.sie_base_url

    def emit(message: str = "") -> None:
        print(redact_secret(message, secret))

    if not sie_configured():
        emit("SIE_API_KEY is not configured; set SIE_API_KEY in .env and retry.")
        return 2

    timeout = args.timeout if args.timeout is not None else settings.sie_timeout_s
    factory = client_factory or real_client_factory
    client: Any = None
    try:
        client = factory(api_key=secret, base_url=base_url, timeout_s=timeout)
        raw_models = client.list_models()
        models = normalize_models(raw_models)
    except Exception as exc:  # noqa: BLE001 - any SIE/transport error maps to exit 3
        emit(f"SIE request failed: {type(exc).__name__}: {redact_secret(exc, secret)}")
        return 3
    finally:
        if client is not None:
            with contextlib.suppress(Exception):
                close = getattr(client, "close", None)
                if callable(close):
                    close()

    shortlist_result = shortlist(models)
    nearest: dict[str, list[str]] = {
        candidate_id: nearest_matches(candidate_id, models)
        for candidate_id, info in shortlist_result.items()
        if not info["present"]
    }
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "base_url": base_url,
        "count": len(models),
        "models": models,
        "shortlist": shortlist_result,
        "nearest_matches": nearest,
    }

    emit("SIE_API_KEY: configured")
    emit(f"base_url: {base_url}")
    emit(f"models listed: {len(models)}")
    emit()
    emit(f"{'candidate':<45} {'status':<8} nearest / matched")
    for candidate_id, info in shortlist_result.items():
        if info["present"]:
            note = str((info["matched"] or {}).get("id", candidate_id))
        else:
            suggestions = nearest.get(candidate_id, [])
            note = ", ".join(suggestions) if suggestions else "-"
        emit(f"{candidate_id:<45} {'present' if info['present'] else 'absent':<8} {note}")

    if args.print_all:
        emit()
        emit("all model ids:")
        for model in sorted(models, key=lambda item: item["id"].lower()):
            emit(f"  {model['id']}")

    if not args.no_write:
        output = Path(args.json_out)
        if not output.is_absolute():
            output = PROJECT_ROOT / output
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            payload = redact_secret(json.dumps(report, indent=2, ensure_ascii=False), secret)
            output.write_text(payload + "\n", encoding="utf-8")
        except OSError as exc:
            emit(f"report write failed: {type(exc).__name__}: {redact_secret(exc, secret)}")
            return 3
        emit()
        emit(f"report: {output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
