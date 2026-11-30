"""Stage 1 run API: honest recording only, no invented extraction."""

EMPTY_JSON = (None, {})


def _create_run(client):
    response = client.post(
        "/api/runs",
        json={"text": "५ किलो टोमॅटो", "language": "mr", "centre_id": "CC-01"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "received"
    assert body["input_type"] == "text"
    assert body["raw_text"] == "५ किलो टोमॅटो"
    assert body["extracted"] in EMPTY_JSON
    assert body["missing_fields"] in EMPTY_JSON
    assert body["matches"] in EMPTY_JSON
    assert body["plan"] in EMPTY_JSON
    return body


def test_create_run(client):
    run = _create_run(client)
    assert run["id"]
    assert run["created_at"]


def test_get_run_includes_trace(client):
    run = _create_run(client)
    response = client.get(f"/api/runs/{run['id']}")
    assert response.status_code == 200
    detail = response.json()
    assert detail["trace"]
    assert len(detail["trace"]) == 1
    assert detail["trace"][0]["step"] == "received"
    assert detail["extracted"] in EMPTY_JSON


def test_list_runs(client):
    run = _create_run(client)
    response = client.get("/api/runs")
    assert response.status_code == 200
    assert any(item["id"] == run["id"] for item in response.json())


def test_clarify_not_implemented(client):
    run = _create_run(client)
    response = client.post(f"/api/runs/{run['id']}/clarify", json={})
    assert response.status_code == 501
    assert "Stage 4" in response.json()["detail"]


def test_unknown_run_returns_404(client):
    assert client.get("/api/runs/does-not-exist").status_code == 404
