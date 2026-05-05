from fastapi.testclient import TestClient

import api.routers.trend_correlation_analysis_endpoint as endpoint_module


def test_trend_correlation_analysis_returns_segment_results(
    trend_correlation_client: TestClient, trend_correlation_payload: dict, monkeypatch
) -> None:
    captured = {}

    def fake_correlation_analysis(**kwargs):
        captured.update(kwargs)
        return {
            "idsite": kwargs["site_id"],
            "metric": kwargs["metric"],
            "denominator_metric": kwargs["denominator_metric"],
            "Dimension": kwargs["dimensions"],
            "prev_start_date": kwargs["prev_start_date"],
            "start_date": kwargs["start_date"],
            "end_date": kwargs["end_date"],
            "top_combined": ["A", "B"],
            "current_segment_drivers": [{"category": "A", "correlation": 0.7, "rank": 1}],
        }

    monkeypatch.setattr(endpoint_module, "correlation_analysis", fake_correlation_analysis)

    response = trend_correlation_client.post(
        "/trend-correlation-analysis", json=trend_correlation_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert body["error"] is None
    assert body["metadata"] == {}
    assert isinstance(body["results"], list)
    assert len(body["results"]) == 1
    assert body["results"][0]["top_combined"] == ["A", "B"]
    assert body["results"][0]["current_segment_drivers"][0]["category"] == "A"
    assert captured["site_id"] == trend_correlation_payload["site_id"]


def test_trend_correlation_analysis_includes_only_set_parameters(
    trend_correlation_client: TestClient, trend_correlation_payload: dict, monkeypatch
) -> None:
    trend_correlation_payload["pen"] = 1.2
    trend_correlation_payload["model"] = "l2"
    trend_correlation_payload["min_size"] = 5
    trend_correlation_payload["jump"] = 1
    trend_correlation_payload["min_correlation_threshold"] = 0.25

    monkeypatch.setattr(
        endpoint_module,
        "correlation_analysis",
        lambda **kwargs: {
            "idsite": kwargs["site_id"],
            "metric": kwargs["metric"],
            "denominator_metric": kwargs["denominator_metric"],
            "Dimension": kwargs["dimensions"],
            "prev_start_date": kwargs["prev_start_date"],
            "start_date": kwargs["start_date"],
            "end_date": kwargs["end_date"],
            "top_combined": [],
            "current_segment_drivers": [],
        },
    )

    response = trend_correlation_client.post(
        "/trend-correlation-analysis", json=trend_correlation_payload
    )

    assert response.status_code == 200
    metadata = response.json()["metadata"]
    assert metadata == {
        "pen": 1.2,
        "model": "l2",
        "min_size": 5,
        "jump": 1,
        "min_correlation_threshold": 0.25,
    }


def test_trend_correlation_analysis_handles_analysis_errors_per_segment(
    trend_correlation_client: TestClient, trend_correlation_payload: dict, monkeypatch
) -> None:
    def fail_correlation_analysis(**kwargs):
        raise RuntimeError("correlation failed")

    monkeypatch.setattr(endpoint_module, "correlation_analysis", fail_correlation_analysis)

    response = trend_correlation_client.post(
        "/trend-correlation-analysis", json=trend_correlation_payload
    )

    assert response.status_code == 200
    body = response.json()
    assert body["error"] is None
    assert len(body["results"]) == 1
    assert body["results"][0]["error"] == "correlation failed"
    assert body["results"][0]["top_combined"] == []
    assert body["results"][0]["current_segment_drivers"] == []
