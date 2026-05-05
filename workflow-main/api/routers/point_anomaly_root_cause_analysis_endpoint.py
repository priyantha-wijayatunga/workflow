from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Union
from pydantic import BaseModel
import logging
import pandas as pd

from api.model.root_cause_analysis_chi_square import (
    root_cause_analysis_chi_square,
    summary_from_aggregates,
)
from api.model.root_cause_analysis_rate import root_cause_analysis_rate

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Point Analysis"])

class PointAnomalyChiSquareOptions(BaseModel):
    p_value_threshold: float = 0.05
    diff_threshold_ratio: float = 0.02


class PointAnomalyChiSquareRequest(BaseModel):
    """
    Pre-aggregated input: one row per dimension value with anomaly and normal counts.
    Caller aggregates over dates (and any other grouping) before calling; no date handling here.
    """
    data: List[Dict[str, Union[str, float, int]]]  # each: attr_val, anomaly_value, normal_value
    options: PointAnomalyChiSquareOptions = PointAnomalyChiSquareOptions()


@router.post(
    "/point-anomaly-root-cause-analysis/chi-square",
    summary="Chi-square root cause analysis from pre-aggregated data",
)
async def point_anomaly_root_cause_chi_square_endpoint(
    request: PointAnomalyChiSquareRequest,
) -> dict:
    """
    Chi-square test on pre-aggregated counts. Each aggregate row has attr_val (dimension value),
    anomaly_value (metric sum on anomaly period), normal_value (metric sum on normal period).
    """
    data = request.data
    opts = request.options

    if not data:
        raise HTTPException(status_code=400, detail="data must be non-empty.")

    try:
        df_summary = summary_from_aggregates(data)
        if df_summary.empty:
            return {"result": []}
        df_significant = root_cause_analysis_chi_square(
            df_summary,
            p_value_threshold=opts.p_value_threshold,
            diff_threshold_ratio=opts.diff_threshold_ratio,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"result": df_significant.to_dict(orient="records")}


# ---- Rate: pre-aggregated data (same shape as chi-square: receive data, return result) ----

class PointAnomalyRootCauseRateOptions(BaseModel):
    min_denominator: int = 50
    p_threshold: float = 0.05
    large_threshold: int = 5000


class PointAnomalyRateRequest(BaseModel):
    """
    Pre-aggregated input: data (rows with dimension_value, numerator_normal,
    denominator_normal, numerator_anomaly, denominator_anomaly) and options.
    Naming aligned with chi-square (anomaly_* / normal_*).
    """
    data: List[Dict[str, Union[str, float, int]]]
    options: PointAnomalyRootCauseRateOptions = PointAnomalyRootCauseRateOptions()


@router.post(
    "/point-anomaly-root-cause-analysis/rate",
    summary="Rate-based root cause analysis from pre-aggregated data",
)
async def point_anomaly_root_cause_rate_endpoint(
    request: PointAnomalyRateRequest,
) -> dict:
    """
    Fisher/Z-test on pre-aggregated rate data. Caller sends data (rows with
    dimension_value, numerator_normal, denominator_normal, numerator_anomaly,
    denominator_anomaly). Returns result list.
    """
    data = request.data
    opts = request.options

    if not data:
        raise HTTPException(status_code=400, detail="data must be non-empty.")

    try:
        df_significant = root_cause_analysis_rate(
            data=data,
            min_denominator=opts.min_denominator,
            p_threshold=opts.p_threshold,
            large_threshold=opts.large_threshold,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if df_significant.empty:
        return {"result": []}

    records = df_significant.to_dict(orient="records")
    return {"result": records}
