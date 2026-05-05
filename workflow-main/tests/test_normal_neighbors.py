from fastapi.testclient import TestClient


def test_normal_neighbors_uses_default_limit_when_omitted(
    normal_neighbors_client: TestClient, normal_neighbors_payload: dict
) -> None:
    response = normal_neighbors_client.post(
        "/normal-neighbors", json=normal_neighbors_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 1
    assert len(body[0]["neighbors"]) <= 10


def test_normal_neighbors_returns_neighbors_for_anomaly(
    normal_neighbors_client: TestClient, normal_neighbors_payload: dict
) -> None:
    response = normal_neighbors_client.post(
        "/normal-neighbors", json=normal_neighbors_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 1

    result = body[0]
    assert result["anomaly_date"] == "2026-01-04"
    assert isinstance(result["neighbors"], list)
    assert 0 < len(result["neighbors"]) <= 10
    assert all(isinstance(date, str) for date in result["neighbors"])


def test_normal_neighbors_respects_custom_limit(
    normal_neighbors_client: TestClient, normal_neighbors_payload: dict
) -> None:
    normal_neighbors_payload["limit"] = 1
    response = normal_neighbors_client.post(
        "/normal-neighbors", json=normal_neighbors_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert len(body[0]["neighbors"]) <= 1


def test_normal_neighbors_invalid_payload_returns_422(
    normal_neighbors_client: TestClient,
) -> None:
    payload = {"limit": 3, "decomposed_data": [{"date": "2026-01-01", "resid": 0.1}]}

    response = normal_neighbors_client.post("/normal-neighbors", json=payload)

    assert response.status_code == 422
