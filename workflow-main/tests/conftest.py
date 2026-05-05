import json
from copy import deepcopy
from pathlib import Path
import sys
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRouter
from fastapi.testclient import TestClient

sys.path.append(str(Path(__file__).resolve().parents[1]))

from api.routers.decompose_timeseries_endpoint import router as decompose_router
from api.routers.detect_changepoints_endpoint import router as changepoints_router
from api.routers.detect_point_anomalies_endpoint import router as point_anomalies_router
from api.routers.get_normal_neighbors_endpoint import router as normal_neighbors_router
from api.routers.trend_correlation_analysis_endpoint import router as trend_correlation_router
from api.routers.point_anomaly_root_cause_analysis_endpoint import router as point_anomaly_root_cause_router


FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def load_json_fixture(filename: str) -> dict[str, Any]:
    fixture_path = FIXTURES_DIR / filename
    with fixture_path.open("r", encoding="utf-8") as file:
        payload = json.load(file)
    return deepcopy(payload)


def build_client(router: APIRouter) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


@pytest.fixture
def decompose_payload() -> dict[str, Any]:
    return load_json_fixture("decompose_timeseries_input.json")


@pytest.fixture
def normal_neighbors_payload() -> dict[str, Any]:
    return load_json_fixture("normal_neighbors_input.json")


@pytest.fixture
def changepoints_payload() -> dict[str, Any]:
    return load_json_fixture("detect_changepoints_input.json")


@pytest.fixture
def point_anomalies_payload() -> dict[str, Any]:
    return load_json_fixture("detect_point_anomalies_input.json")


@pytest.fixture
def trend_correlation_payload() -> dict[str, Any]:
    return load_json_fixture("trend_correlation_analysis_input.json")


@pytest.fixture
def point_anomaly_root_cause_payload() -> dict[str, Any]:
    return load_json_fixture("point_anomaly_root_cause_analysis_input.json")


@pytest.fixture
def point_anomaly_root_cause_rate_payload() -> dict[str, Any]:
    return load_json_fixture("point_anomaly_root_cause_rate_input.json")


@pytest.fixture
def point_anomaly_root_cause_client() -> TestClient:
    return build_client(point_anomaly_root_cause_router)


@pytest.fixture
def decompose_client() -> TestClient:
    return build_client(decompose_router)


@pytest.fixture
def normal_neighbors_client() -> TestClient:
    return build_client(normal_neighbors_router)


@pytest.fixture
def changepoints_client() -> TestClient:
    return build_client(changepoints_router)


@pytest.fixture
def point_anomalies_client() -> TestClient:
    return build_client(point_anomalies_router)


@pytest.fixture
def trend_correlation_client() -> TestClient:
    return build_client(trend_correlation_router)
