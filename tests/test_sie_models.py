"""Unit tests for scripts/check_sie_models.py — no network, no real SIE client."""

from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from scripts import check_sie_models as csm

SECRET = "sk-FAKE-TEST-SECRET-DO-NOT-LEAK-9f8e7d"


def test_redact_secret_removes_secret_including_traceback_text():
    text = (
        "Traceback (most recent call last):\n"
        "  request with Authorization Bearer sk-FAKE-TEST-SECRET-DO-NOT-LEAK-9f8e7d failed\n"
    )
    redacted = csm.redact_secret(text, SECRET)
    assert SECRET not in redacted
    assert "[redacted]" in redacted
    assert "Traceback (most recent call last)" in redacted
    assert csm.redact_secret("unchanged", "") == "unchanged"


def test_normalize_model_handles_dict_pydantic_dataclass_and_plain_object():
    # The installed SDK's ModelInfo uses `name`, not `id`.
    assert csm.normalize_model({"name": "m1", "inputs": ["text"]})["id"] == "m1"

    class PydanticStyle:
        def model_dump(self):
            return {"id": "m2", "capabilities": ["ocr"], "description": "pydantic"}

    @dataclass
    class DataModel:
        id: str
        description: str

    class Plain:
        id = "m4"
        modalities = ["image", "text"]

    pydantic_result = csm.normalize_model(PydanticStyle())
    assert pydantic_result["id"] == "m2"
    assert pydantic_result["capabilities"] == ["ocr"]

    dataclass_result = csm.normalize_model(DataModel("m3", "dataclass"))
    assert dataclass_result == {"id": "m3", "description": "dataclass"}

    plain_result = csm.normalize_model(Plain())
    assert plain_result["id"] == "m4"
    assert plain_result["modalities"] == ["image", "text"]


def test_normalize_models_unwraps_models_key():
    models = csm.normalize_models({"models": [{"name": "a"}, {"id": "b"}]})
    assert [model["id"] for model in models] == ["a", "b"]


def test_shortlist_is_exact_and_case_sensitive():
    models = [{"id": "ABC"}, {"id": "lower/id"}]
    result = csm.shortlist(models, ["ABC", "abc", "lower/id", "missing"])
    assert result["ABC"]["present"] is True
    assert result["ABC"]["matched"] == {"id": "ABC"}
    assert result["abc"]["present"] is False
    assert result["abc"]["matched"] is None
    assert result["lower/id"]["present"] is True
    assert result["missing"]["present"] is False


def test_nearest_matches_suggests_similar_last_segment():
    models = [
        {"id": "other/GLM-OCR-v2"},
        {"id": "lightonai/LightOnOCR-2-1B"},
        {"id": "x/unrelated"},
    ]
    assert "other/GLM-OCR-v2" in csm.nearest_matches("zai-org/GLM-OCR", models)
    assert "lightonai/LightOnOCR-2-1B" in csm.nearest_matches(
        "lightonai/LightOnOCR-3-4B", models
    )
    assert csm.nearest_matches("zai-org/GLM-OCR", [{"id": "x/unrelated"}]) == []


class FakeClient:
    """Stands in for sie_sdk.SIEClient; never imports the real SDK."""

    def __init__(self, *, api_key, base_url, timeout_s):
        self.api_key = api_key
        self.base_url = base_url
        self.timeout_s = timeout_s
        self.closed = False

    def list_models(self):
        return [
            {"name": "zai-org/GLM-OCR", "inputs": ["image"], "state": "available"},
            {"name": "docling", "inputs": ["document"]},
        ]

    def close(self):
        self.closed = True


def test_main_with_fake_client_writes_safe_report(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(csm.settings, "sie_api_key", SECRET)
    monkeypatch.setattr(csm.settings, "sie_base_url", "https://api.superlinked.com")
    out = tmp_path / "report.json"

    created = {}

    def factory(*, api_key, base_url, timeout_s):
        created["client"] = FakeClient(api_key=api_key, base_url=base_url, timeout_s=timeout_s)
        return created["client"]

    assert csm.main(["--json-out", str(out)], client_factory=factory) == 0
    assert created["client"].closed is True

    report_text = out.read_text(encoding="utf-8")
    console = capsys.readouterr().out
    assert SECRET not in report_text
    assert SECRET not in console
    assert "SIE_API_KEY: configured" in console
    report = json.loads(report_text)
    assert report["count"] == 2
    assert report["shortlist"]["zai-org/GLM-OCR"]["present"] is True
    assert report["shortlist"]["Qwen/Qwen3-Embedding-4B"]["present"] is False
    assert report["nearest_matches"]["Qwen/Qwen3-Embedding-4B"] == []


def test_main_without_key_returns_2(monkeypatch, capsys):
    monkeypatch.setattr(csm.settings, "sie_api_key", "")
    monkeypatch.setattr(csm.settings, "sie_base_url", "https://api.superlinked.com")
    monkeypatch.setattr(csm.settings, "sie_enabled", True)

    def unexpected_factory(**kwargs):  # pragma: no cover - must never be called
        pytest.fail("client factory must not be called without a key")

    assert csm.main(["--no-write"], client_factory=unexpected_factory) == 2
    output = capsys.readouterr().out
    assert "SIE_API_KEY" in output
    assert "Traceback" not in output


def test_main_redacts_secret_from_sie_exception(monkeypatch, capsys):
    monkeypatch.setattr(csm.settings, "sie_api_key", SECRET)
    monkeypatch.setattr(csm.settings, "sie_base_url", "https://api.superlinked.com")

    def failing_factory(**kwargs):
        raise RuntimeError(f"401 unauthorized for key {SECRET}")

    assert csm.main(["--no-write"], client_factory=failing_factory) == 3
    output = capsys.readouterr().out
    assert "[redacted]" in output
    assert SECRET not in output
    assert "RuntimeError" in output
