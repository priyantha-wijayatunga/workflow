from copy import deepcopy
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient


# ---- Chi-square endpoint: POST .../chi-square (aggregate rows only) ----

def test_chi_square_returns_200_and_structure(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """Chi-square endpoint returns 200 and expected response shape."""
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/chi-square",
        json=point_anomaly_root_cause_payload,
    )
    assert response.status_code == 200
    body = response.json()
    assert list(body.keys()) == ["result"]
    assert isinstance(body["result"], list)


def test_chi_square_returns_significant_differences(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """Chi-square with skewed data returns result records."""
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/chi-square",
        json=point_anomaly_root_cause_payload,
    )
    assert response.status_code == 200
    body = response.json()
    records = body["result"]
    assert len(records) >= 1
    first = records[0]
    assert "dimension_value" in first
    assert "p_value" in first
    assert "difference" in first


def test_chi_square_empty_data_returns_400(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """Empty data returns 400."""
    payload = deepcopy(point_anomaly_root_cause_payload)
    payload["data"] = []
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/chi-square",
        json=payload,
    )
    assert response.status_code == 400
    assert "data" in response.json()["detail"].lower()


def test_chi_square_invalid_data_missing_columns_returns_400(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """Data missing dimension_value, anomaly_value or normal_value returns 400."""
    payload = deepcopy(point_anomaly_root_cause_payload)
    payload["data"] = [{"dimension_value": "A", "anomaly_value": 50}]
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/chi-square",
        json=payload,
    )
    assert response.status_code == 400


def test_chi_square_all_anomaly_values_zero_returns_200_empty_result(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """When all anomaly_value entries are zero, endpoint returns 200 with empty result (no chi2 error)."""
    payload = deepcopy(point_anomaly_root_cause_payload)
    payload["data"] = [
        {"dimension_value": "A", "anomaly_value": 0, "normal_value": 100},
        {"dimension_value": "B", "anomaly_value": 0, "normal_value": 50},
    ]
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/chi-square",
        json=payload,
    )
    assert response.status_code == 200
    assert response.json() == {"result": []}


# ---- Rate endpoint: POST .../rate (receive data, return result) ----

def test_rate_returns_200_and_structure(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_rate_payload: dict,
) -> None:
    """Rate endpoint returns 200 and expected response shape."""
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/rate",
        json=point_anomaly_root_cause_rate_payload,
    )
    assert response.status_code == 200
    body = response.json()
    assert list(body.keys()) == ["result"]
    assert isinstance(body["result"], list)


def test_rate_returns_result_with_rate_fields(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_rate_payload: dict,
) -> None:
    """Rate endpoint returns records with rate-specific fields when significant."""
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/rate",
        json=point_anomaly_root_cause_rate_payload,
    )
    assert response.status_code == 200
    body = response.json()
    records = body["result"]
    for rec in records:
        assert "anomaly_rate" in rec or "baseline_rate" in rec
        assert "dimension_value" in rec
        assert "p_value" in rec


def test_rate_empty_data_returns_400(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_rate_payload: dict,
) -> None:
    """Empty data returns 400."""
    payload = deepcopy(point_anomaly_root_cause_rate_payload)
    payload["data"] = []
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/rate",
        json=payload,
    )
    assert response.status_code == 400
    assert "data" in response.json()["detail"].lower()


def test_rate_with_fixture_data_returns_expected_structure(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_rate_payload: dict,
) -> None:
    """Rate endpoint with fixture data returns result list with analysis fields only."""
    response = point_anomaly_root_cause_client.post(
        "/point-anomaly-root-cause-analysis/rate",
        json=point_anomaly_root_cause_rate_payload,
    )
    assert response.status_code == 200
    body = response.json()
    assert list(body.keys()) == ["result"]
    assert isinstance(body["result"], list)
    for rec in body["result"]:
        assert "dimension_value" in rec
        assert "anomaly_rate" in rec
        assert "baseline_rate" in rec
        assert "p_value" in rec
        assert "anomaly_value" in rec
        assert "method" in rec


# ---- Complete flow: caller loops over dimensions and anomaly dates ----

def test_complete_point_anomaly_root_cause_analysis_chi_square_flow(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_payload: dict,
) -> None:
    """
    Full flow: decompose → anomaly dates → for each dimension fetch data (mocked)
    → call chi-square API with data → store (mocked).
    """
    decompose_result = [
        {"date": "2026-01-01", "anomaly": 0, "resid": 0.05},
        {"date": "2026-01-04", "anomaly": 1, "resid": 1.2},
        {"date": "2026-01-07", "anomaly": 0, "resid": 0.05},
    ]
    anomaly_dates = [r["date"] for r in decompose_result if r.get("anomaly")]
    assert anomaly_dates == ["2026-01-04"]

    dimensions = ["page"]

    def mock_fetch_data(_site_id: int, anomaly_date: str, dimension: str, _metric: str) -> list:
        assert anomaly_date in anomaly_dates
        assert dimension in dimensions
        return point_anomaly_root_cause_payload["data"]

    mock_fetch = Mock(side_effect=mock_fetch_data)
    store_calls: list = []

    def mock_store(analysis_result: dict) -> None:
        store_calls.append(analysis_result)

    site_id = 1
    for anomaly_date in anomaly_dates:
        for dimension in dimensions:
            data = mock_fetch(site_id, anomaly_date, dimension, "pageviews")
            request_body = {"data": data, "options": point_anomaly_root_cause_payload.get("options", {})}
            response = point_anomaly_root_cause_client.post(
                "/point-anomaly-root-cause-analysis/chi-square",
                json=request_body,
            )
            assert response.status_code == 200, response.text
            mock_store(response.json())

    assert mock_fetch.call_count == len(anomaly_dates) * len(dimensions)
    assert len(store_calls) == 1
    stored = store_calls[0]
    assert list(stored.keys()) == ["result"]
    assert isinstance(stored["result"], list)
    assert len(stored["result"]) >= 1
    first_record = stored["result"][0]
    assert "dimension_value" in first_record
    assert "p_value" in first_record


def test_complete_point_anomaly_root_cause_analysis_rate_flow(
    point_anomaly_root_cause_client: TestClient,
    point_anomaly_root_cause_rate_payload: dict,
) -> None:
    """
    Full flow for rate: decompose → anomaly dates → for each dimension fetch
    data (mocked) → call rate API with data → store (mocked).
    """
    decompose_result = [
        {"date": "2026-01-01", "anomaly": 0, "resid": 0.03},
        {"date": "2026-01-05", "anomaly": 1, "resid": 0.9},
    ]
    anomaly_dates = [r["date"] for r in decompose_result if r.get("anomaly")]
    assert anomaly_dates == ["2026-01-05"]

    dimensions = ["page"]

    def mock_fetch_rate_data(_site_id: int, anomaly_date: str, dimension: str) -> dict:
        assert anomaly_date in anomaly_dates
        assert dimension in dimensions
        return deepcopy(point_anomaly_root_cause_rate_payload)

    mock_fetch = Mock(side_effect=mock_fetch_rate_data)
    store_calls: list = []

    def mock_store(analysis_result: dict) -> None:
        store_calls.append(analysis_result)

    site_id = 1
    for anomaly_date in anomaly_dates:
        for dimension in dimensions:
            payload = mock_fetch(site_id, anomaly_date, dimension)
            response = point_anomaly_root_cause_client.post(
                "/point-anomaly-root-cause-analysis/rate",
                json=payload,
            )
            assert response.status_code == 200, response.text
            mock_store(response.json())

    assert mock_fetch.call_count == 1
    assert len(store_calls) == 1
    stored = store_calls[0]
    assert list(stored.keys()) == ["result"]
    if stored["result"]:
        assert "dimension_value" in stored["result"][0]
        assert "p_value" in stored["result"][0]
