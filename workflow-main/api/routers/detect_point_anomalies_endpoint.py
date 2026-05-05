# routers/anomaly_router.py
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Optional,Union
from pydantic import BaseModel
import pandas as pd
import time
from api.model.anomaly_detection_models import run_ensemble

router = APIRouter(tags=["Detect Anomalies"])

class AutoSignumOptions(BaseModel):
    window_size: int = 40
    base_k: float = 3.5

class EnhancedZScoreOptions(BaseModel):
    threshold: float = 3.5

class IsolationForestOptions(BaseModel):
    n_estimators: int = 250
    contamination: float = 0.03
    random_state: int = 42
    train_percentile: int = 97

class LOFOptions(BaseModel):
    n_neighbors: int = 20
    contamination: float = 0.03
    train_percentile: int = 97

class OCSVMOptions(BaseModel):
    kernel: str = "rbf"
    gamma: str = "scale"
    nu: float = 0.03
    train_percentile: int = 97

class AutoEncoderOptions(BaseModel):
    hidden1: int = 16
    hidden2: int = 8
    epochs: int = 20
    batch_size: int = 32
    train_percentile: int = 95

class EnsembleOptions(BaseModel):
    vote_threshold: int = 2
    score_percentile: int = 97

class DetectPointAnomaliesRequest(BaseModel):
    analysis_data: List
    train_data: Optional[List] = None
    auto_signum: AutoSignumOptions = AutoSignumOptions()
    enhanced_zscore: EnhancedZScoreOptions = EnhancedZScoreOptions()
    isolation_forest: IsolationForestOptions = IsolationForestOptions()
    lof: LOFOptions = LOFOptions()
    ocsvm: OCSVMOptions = OCSVMOptions()
    auto_encoder: AutoEncoderOptions = AutoEncoderOptions()
    ensemble: EnsembleOptions = EnsembleOptions()    
    anomaly_detection_models: List[str] = ["auto_signum", "enhanced_zscore", "isolation_forest", "lof", "ocsvm", "auto_encoder"]

@router.post("/detect-point-anomalies", summary="Detect point anomalies in a decomposed time series")
async def detect_point_anomalies_endpoint(request: DetectPointAnomaliesRequest):
    """
    Detect point anomalies in a decomposed time series.
    """
    try:
        # Model configuration
        anomaly_detection_config = {
            "auto_signum": request.auto_signum,
            "enhanced_zscore": request.enhanced_zscore,
            "isolation_forest": request.isolation_forest,
            "lof": request.lof,
            "ocsvm": request.ocsvm,
            "auto_encoder": request.auto_encoder,
            "ensemble": request.ensemble,
            "anomaly_detection_models": request.anomaly_detection_models
        }

        df = pd.DataFrame(request.analysis_data)

        if request.train_data is not None:
            df_train = pd.DataFrame(request.train_data)
        else:
            df_train = df.copy()

        # ── Anomaly ──────────────────────────────
        anomaly_start = time.perf_counter()
        ensemble, model_timings = run_ensemble(df_train, df, config=anomaly_detection_config)
        anomaly_seconds = time.perf_counter() - anomaly_start

        included_model_metadata = {
            name: anomaly_detection_config[name]
            for name in request.anomaly_detection_models
            if name in anomaly_detection_config
        }

        ensemble["date"] = ensemble.index.strftime('%Y-%m-%d')           

        return {
            "result": ensemble.to_dict(orient="records"),
            "metadata": {
                "anomaly_detection_models": request.anomaly_detection_models,
                "ensemble": request.ensemble,                
                **included_model_metadata,
                "timings": {
                    "anomaly_seconds": anomaly_seconds,
                    "anomaly_model_seconds": model_timings,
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
        print(f"Error in detect_point_anomalies_endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}")