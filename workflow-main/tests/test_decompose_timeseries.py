from fastapi.testclient import TestClient


def test_decompose_timeseries_uses_default_options(
    decompose_client: TestClient, decompose_payload: dict
) -> None:
    response = decompose_client.post("/decompose-timeseries", json=decompose_payload)

    assert response.status_code == 200
    metadata = response.json()["metadata"]
    assert metadata["decompose_model"] == "prophet"
    assert metadata["prophet_options"] == {
        "yearly_seasonality": False,
        "weekly_seasonality": True,
        "daily_seasonality": False,
        "changepoint_prior_scale": 0.8,
        "changepoint_range": 0.95,
        "n_changepoints": 60,
    }


def test_decompose_timeseries_returns_expected_response_shape(
    decompose_client: TestClient, decompose_payload: dict
) -> None:
    response = decompose_client.post("/decompose-timeseries", json=decompose_payload)

    assert response.status_code == 200
    body = response.json()
    assert "result" in body
    assert "metadata" in body

    result = body["result"]
    metadata = body["metadata"]
    assert isinstance(result, list)
    assert len(result) == len(decompose_payload["data"])
    assert metadata["metric"] == decompose_payload["metric"]
    assert metadata["decompose_model"] == "prophet"

    first_row = result[0]
    expected_keys = {"date", "visits", "trend", "resid", "season"}
    assert expected_keys.issubset(first_row.keys())
    assert isinstance(first_row["date"], str)


def test_decompose_timeseries_accepts_custom_mstl_options(
    decompose_client: TestClient, decompose_payload: dict
) -> None:
    decompose_payload["decompose_model"] = "mstl"
    decompose_payload["mstl_options"] = {"seasonal_period": 5}
    response = decompose_client.post("/decompose-timeseries", json=decompose_payload)

    assert response.status_code == 200
    metadata = response.json()["metadata"]
    assert metadata["decompose_model"] == "mstl"
    assert metadata["mstl_options"] == {"seasonal_period": 5}


def test_decompose_timeseries_accepts_all_custom_prophet_options(
    decompose_client: TestClient, decompose_payload: dict
) -> None:
    decompose_payload["prophet_options"] = {
        "yearly_seasonality": True,
        "weekly_seasonality": True,
        "daily_seasonality": True,
        "changepoint_prior_scale": 0.2,
        "changepoint_range": 0.8,
        "n_changepoints": 20,
    }
    response = decompose_client.post("/decompose-timeseries", json=decompose_payload)

    assert response.status_code == 200
    metadata = response.json()["metadata"]
    assert metadata["decompose_model"] == "prophet"
    assert metadata["prophet_options"] == {
        "yearly_seasonality": True,
        "weekly_seasonality": True,
        "daily_seasonality": True,
        "changepoint_prior_scale": 0.2,
        "changepoint_range": 0.8,
        "n_changepoints": 20,
    }


def test_decompose_timeseries_invalid_model_returns_400(
    decompose_client: TestClient, decompose_payload: dict
) -> None:
    decompose_payload["decompose_model"] = "invalid-model"

    response = decompose_client.post("/decompose-timeseries", json=decompose_payload)

    assert response.status_code == 400
    body = response.json()
    assert "detail" in body
    assert "Unknown model: invalid-model" in body["detail"]
