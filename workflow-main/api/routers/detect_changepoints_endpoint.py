# routers/anomaly_router.py
import time
from fastapi import APIRouter, HTTPException
from typing import Any, Dict, List, Optional
from pydantic import BaseModel
import pandas as pd


from api.model.change_point import find_change_points

router = APIRouter(tags=["Detect Change Points"])

class ChangePointOptions(BaseModel):
    pen: Optional[float] = 3
    model: Optional[str] = "l2"
    min_size: Optional[int] = 10
    jump: Optional[int] = 5

class DetectChangePointsRequest(BaseModel):
    data: List[Dict[str, Any]]
    change_point_options: ChangePointOptions = ChangePointOptions()

@router.post("/detect-changepoints", summary="Detect change points in a decomposed time series")
async def detect_changepoints_endpoint(request: DetectChangePointsRequest):
    """
    Decomposes a time series and detects anomalies using data from fetch-daily-statistics.
    """
    try:
        # Accept the preferred shape (data as row records) and keep
        # temporary compatibility with older nested payloads.
        raw = request.data
        if raw and isinstance(raw[0], dict) and "result" in raw[0]:
            raw = raw[0]["result"]
        df = pd.DataFrame(raw)
       
        df["change_point"] = False

        # Detect change points using the result DataFrame directly
        # Find change point indices (result already has 'trend' column and date index)
        change_point_start = time.perf_counter()
        change_point_indices = find_change_points(
            data=df,
            pen=request.change_point_options.pen,
            model=request.change_point_options.model,
            min_size=request.change_point_options.min_size,
            jump=request.change_point_options.jump
        )
        change_point_seconds = time.perf_counter() - change_point_start
        
        # Set change_point to True for detected change point indices
        valid_indices = [idx for idx in change_point_indices if idx < len(df)]
        if valid_indices:
            df.iloc[valid_indices, df.columns.get_loc("change_point")] = True
    

        return {
            "result": df[["date", "change_point"]].to_dict(orient="records"),
            "metadata": {
                "change_point_options": request.change_point_options,
                "timings": {
                    "change_point_seconds": change_point_seconds,
                },
            }
        }
    
    except ValueError as e:
        # Only report as date error if actually related to dates
        if "date" in str(e).lower():    
            raise HTTPException(status_code=400, detail=f"Invalid date format: {str(e)}")
        else:
            raise HTTPException(status_code=400, detail=f"Value error: {str(e)}")
    except TypeError as e:
        raise HTTPException(status_code=400, detail=f"Type error: {str(e)}")
    except Exception as e:
        print(f"Error in detect_changepoints_endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")