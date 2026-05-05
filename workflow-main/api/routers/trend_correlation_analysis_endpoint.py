# api/routers/analyze_all_pairs.py
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Dict, Optional, Any

# Your analysis function
from api.model.correlation_analysis import correlation_analysis
from api.model.change_point import get_change_point_dates

# Your DB save functions (your actual paths)
from api.db.store_trend_correlation_analysis import store_trend_correlation_analysis

router = APIRouter(tags=["Trend Analysis"])

class TrendCorrelationAnalysisRequest(BaseModel):
    data: List[Dict[str, Any]]
    
    site_id: int
    metric: str = "visits"
    denominator_metric: Optional[str] = None
    dimensions: str = "referrerType"
    top_n: int = 10
    
    # From Dify Start node
    pen: Optional[float] = None
    model: Optional[str] = None
    min_size: Optional[int] = None
    jump: Optional[int] = None
    min_correlation_threshold: Optional[float] = None

    # DRY RUN CONTROL — default True for safety
    dryrun: bool = True

@router.post("/trend-correlation-analysis")
async def trend_correlation_analysis_all_segments(request: TrendCorrelationAnalysisRequest):
    # Build segmentation result from decompose_result
    dates = get_change_point_dates(request.data)
    results = []
    
    error = None

    # === 1. Run correlation analysis (always) ===
    for i in range(len(dates) - 2):
        try:
            result = correlation_analysis(
                prev_start_date=dates[i],
                start_date=dates[i+1],
                end_date=dates[i+2],
                site_id=request.site_id,
                metric=request.metric,
                denominator_metric=request.denominator_metric,
                dimensions=request.dimensions,
                top_n=request.top_n,
                min_correlation_threshold=request.min_correlation_threshold
            )
            results.append(result)
        except Exception as e:
            results.append({
                "prev_start_date": dates[i],
                "start_date": dates[i+1],
                "end_date": dates[i+2],
                "error": str(e),
                "top_combined": [],
                "current_segment_drivers": []
            })


    # Build parameters dict for saving
    parameters = {
        k: v for k, v in {
            "pen": request.pen,
            "model": request.model,
            "min_size": request.min_size,
            "jump": request.jump,
            "min_correlation_threshold": request.min_correlation_threshold
        }.items() if v is not None
    }


    # DRY RUN MODE
    if not request.dryrun:
        try:
            store_trend_correlation_analysis(
                correlation_result=results,
                site_id=request.site_id,
                metric=request.metric,
                attribute_column=request.attribute_column
            )

        except Exception as e:
            error = str(e)

    return {
        "metadata": parameters,
        "results": results,
        "error": error
    }