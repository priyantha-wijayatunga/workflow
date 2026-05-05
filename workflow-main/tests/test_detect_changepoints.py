from fastapi.testclient import TestClient


def test_detect_changepoints_uses_default_options(
    changepoints_client: TestClient, changepoints_payload: dict
) -> None:
    response = changepoints_client.post(
        "/detect-changepoints", json=changepoints_payload
    )

    assert response.status_code == 200
    metadata = response.json()["metadata"]
    options = metadata["change_point_options"]
    assert options["pen"] == 3
    assert options["model"] == "l2"
    assert options["min_size"] == 10
    assert options["jump"] == 5


def test_detect_changepoints_returns_change_point_flags(
    changepoints_client: TestClient, changepoints_payload: dict
) -> None:
    response = changepoints_client.post(
        "/detect-changepoints", json=changepoints_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert "result" in body
    assert "metadata" in body

    result = body["result"]
    assert isinstance(result, list)
    assert len(result) == len(changepoints_payload["data"])

    assert all("date" in row and "change_point" in row for row in result)
    assert all(isinstance(row["change_point"], bool) for row in result)
    assert any(row["change_point"] for row in result)


def test_detect_changepoints_accepts_all_custom_options(
    changepoints_client: TestClient, changepoints_payload: dict
) -> None:
    changepoints_payload["change_point_options"] = {
        "pen": 1.5,
        "model": "rbf",
        "min_size": 2,
        "jump": 1,
    }
    response = changepoints_client.post(
        "/detect-changepoints", json=changepoints_payload
    )

    assert response.status_code == 200
    options = response.json()["metadata"]["change_point_options"]
    assert options["pen"] == 1.5
    assert options["model"] == "rbf"
    assert options["min_size"] == 2
    assert options["jump"] == 1


def test_detect_changepoints_invalid_trend_returns_400(
    changepoints_client: TestClient, changepoints_payload: dict
) -> None:
    changepoints_payload["data"][0]["trend"] = 0

    response = changepoints_client.post(
        "/detect-changepoints", json=changepoints_payload
    )

    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "non-positive trend values" in body["detail"]
