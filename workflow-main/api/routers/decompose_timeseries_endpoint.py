# routers/anomaly_router.py
from fastapi import APIRouter, HTTPException
from typing import List, Optional
from pydantic import BaseModel
import pandas as pd
from api.model.decompose_timeseries_pipeline import decompose_timeseries_pipeline

router = APIRouter(tags=["Decompose Timeseries"])

class MSTLOptions(BaseModel):
    seasonal_period: int = 7
    
class ProphetOptions(BaseModel):
    yearly_seasonality: bool = False
    weekly_seasonality: bool = True
    daily_seasonality: bool = False
    changepoint_prior_scale: float = 0.8
    changepoint_range: float = 0.95
    n_changepoints: int = 60
    
class DecomposeRequest(BaseModel):
    metric: str 
    data: List
    denominator_metric: Optional[str] = None
    decompose_model: str = "prophet"    
    mstl_options: Optional[MSTLOptions] = MSTLOptions()
    prophet_options: Optional[ProphetOptions] = ProphetOptions()

@router.post("/decompose-timeseries", summary="Decompose time series and detect anomalies")
async def decompose_timeseries_endpoint(request: DecomposeRequest):
    """
    Decomposes a time series and detects anomalies using data from fetch-daily-statistics.
    """
    try:
        metric = request.metric
        df = pd.DataFrame(request.data)
        #raw = request.data[0]["data"]["results"][0]["data"]
        #df = pd.DataFrame(raw)


        result = decompose_timeseries_pipeline(
            df=df,
            metric=metric,           
            denominator_metric=request.denominator_metric,        
            decompose_model=request.decompose_model,
            mstl_options=request.mstl_options,
            prophet_options=request.prophet_options,                
        )

        # Add date column to result
        result["date"] = result.index.strftime('%Y-%m-%d')           

        return {
            "result": result.to_dict(orient="records"),
            "metadata": {
                "metric": metric,
                "denominator_metric": request.denominator_metric,
                "decompose_model": request.decompose_model,
                **({"mstl_options": request.mstl_options} if request.decompose_model == "mstl" else {}),
                **({"prophet_options": request.prophet_options} if request.decompose_model == "prophet" else {}),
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
        print(f"Error in decompose_timeseries_endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")