from fastapi.testclient import TestClient


def test_detect_point_anomalies_returns_expected_response_shape(
    point_anomalies_client: TestClient, point_anomalies_payload: dict
) -> None:
    response = point_anomalies_client.post(
        "/detect-point-anomalies", json=point_anomalies_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert "result" in body
    assert "metadata" in body

    result = body["result"]
    assert isinstance(result, list)
    assert len(result) == len(point_anomalies_payload["analysis_data"])
    assert all("date" in row and "anomaly" in row for row in result)
    assert all(isinstance(row["anomaly"], bool) for row in result)

    metadata = body["metadata"]
    assert metadata["anomaly_detection_models"] == ["enhanced_zscore"]
    assert "enhanced_zscore" in metadata
    assert "ensemble" in metadata
    assert "timings" in metadata
    assert "anomaly_seconds" in metadata["timings"]
    assert "anomaly_model_seconds" in metadata["timings"]


def test_detect_point_anomalies_invalid_date_returns_400(
    point_anomalies_client: TestClient, point_anomalies_payload: dict
) -> None:
    point_anomalies_payload["analysis_data"][0]["date"] = "bad-date"

    response = point_anomalies_client.post(
        "/detect-point-anomalies", json=point_anomalies_payload
    )

    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "Invalid date format" in body["detail"]


def test_detect_point_anomalies_supports_all_models(
    point_anomalies_client: TestClient, point_anomalies_payload: dict
) -> None:
    point_anomalies_payload["anomaly_detection_models"] = [
        "auto_signum",
        "enhanced_zscore",
        "isolation_forest",
        "lof",
        "ocsvm",
        "auto_encoder",
    ]
    point_anomalies_payload["auto_signum"] = {"window_size": 10, "base_k": 3.0}
    point_anomalies_payload["enhanced_zscore"] = {"threshold": 3.0}
    point_anomalies_payload["isolation_forest"] = {
        "n_estimators": 30,
        "contamination": 0.1,
        "random_state": 42,
        "train_percentile": 90,
    }
    point_anomalies_payload["lof"] = {
        "n_neighbors": 5,
        "contamination": 0.1,
        "train_percentile": 90,
    }
    point_anomalies_payload["ocsvm"] = {
        "kernel": "rbf",
        "gamma": "scale",
        "nu": 0.1,
        "train_percentile": 90,
    }
    point_anomalies_payload["auto_encoder"] = {
        "hidden1": 8,
        "hidden2": 4,
        "epochs": 1,
        "batch_size": 8,
        "train_percentile": 90,
    }
    point_anomalies_payload["ensemble"] = {"vote_threshold": 2, "score_percentile": 90}

    response = point_anomalies_client.post(
        "/detect-point-anomalies", json=point_anomalies_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["result"], list)
    assert len(body["result"]) == len(point_anomalies_payload["analysis_data"])
    assert all("date" in row and "anomaly" in row for row in body["result"])

    metadata = body["metadata"]
    assert (
        metadata["anomaly_detection_models"]
        == point_anomalies_payload["anomaly_detection_models"]
    )
    assert "timings" in metadata
    assert "anomaly_model_seconds" in metadata["timings"]
    for model_name in point_anomalies_payload["anomaly_detection_models"]:
        assert model_name in metadata
        assert model_name in metadata["timings"]["anomaly_model_seconds"]
