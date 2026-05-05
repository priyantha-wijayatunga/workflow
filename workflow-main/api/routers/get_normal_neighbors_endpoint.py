from fastapi import APIRouter, HTTPException
import logging
from typing import Dict, Any, List
import pandas as pd
from pydantic import BaseModel, Field,field_validator
from api.model.get_normal_neighbors import get_normal_neighbors


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

router = APIRouter(tags=["Point Analysis"])


DATE_FORMAT = "%Y-%m-%d"

class NormalNeighborsRequest(BaseModel):
    """Pydantic model for request validation."""
    limit: int = Field(default=10, ge=1, description="Limit the number of neighbors to return")
    decomposed_data: List[Dict[str, Any]] = Field(..., description="Decomposed data as a list of records from decompose_timeseries endpoint")

    @field_validator('decomposed_data', mode='before')
    @classmethod
    def validate_decomposed_data(cls, v: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate decomposed_data is a list with date, resid, and anomaly fields."""
        if not isinstance(v, list) or not v:
            raise ValueError("decomposed_data must be a non-empty list")
        for item in v:
            if not isinstance(item, dict):
                raise ValueError("Each decomposed_data item must be a dict")
            if 'date' not in item or 'resid' not in item or 'anomaly' not in item:
                raise ValueError("Each decomposed_data item must have 'date', 'resid', and 'anomaly' fields")
            try:
                pd.to_datetime(item['date'])
            except ValueError:
                raise ValueError(f"Invalid date: {item['date']}")
            if not isinstance(item['resid'], (int, float)):
                raise ValueError(f"resid must be numeric, got: {item['resid']}")
            # Allow both boolean and int (0/1) for anomaly field
            if not isinstance(item['anomaly'], (bool, int)):
                raise ValueError(f"anomaly must be a boolean or int (0/1), got: {item['anomaly']}")
            if isinstance(item['anomaly'], int) and item['anomaly'] not in [0, 1]:
                raise ValueError(f"anomaly must be 0 or 1 if int, got: {item['anomaly']}")
        return v

@router.post("/normal-neighbors", summary="Get normal neighboring dates for all anomalies")
async def get_normal_neighbors_endpoint(
    body: NormalNeighborsRequest
) -> List[Dict[str, Any]]:
    """
    Identifies normal neighbors for all anomaly dates using provided decomposed data.

    Args:
        body: Request body with decomposed_data (list format from decompose_timeseries endpoint), neighbors, and output format.

    Returns:
        List[Dict]: List of results, each containing anomaly_date and neighbors.

    Raises:
        HTTPException: For invalid inputs (400) or server errors (500).
    """

    try:
        # Extract parameters
        limit = body.limit
        decomposed_data = body.decomposed_data
        
        # Extract resid data from list format (matching decompose_timeseries_endpoint output)
        dates = [pd.to_datetime(item['date']) for item in decomposed_data]
        resids = [item['resid'] for item in decomposed_data]
        anomalies = [item['anomaly'] for item in decomposed_data]
        df_ts = pd.DataFrame({'resid': resids, 'anomaly': anomalies}, index=dates)
        df_ts.index.name = 'date'

        # Find all anomaly dates (handle both boolean True and int 1)
        anomaly_dates = df_ts[df_ts['anomaly'].astype(bool)].index
        
        if len(anomaly_dates) == 0:
            logger.info("No anomalies found in decomposed_data")
            return []

        # Process each anomaly date
        results = []
        for anomaly_date in anomaly_dates:
            try:
                neighbors_result = get_normal_neighbors(
                    anomaly_date=anomaly_date,
                    timeseries=df_ts[['resid']],
                    limit=limit,
                )

                # Prepare result for this anomaly date
                neighbors_payload = [date.strftime(DATE_FORMAT) if isinstance(date, pd.Timestamp) else date for date in neighbors_result]

                result = {
                    "anomaly_date": anomaly_date.strftime(DATE_FORMAT),
                    "neighbors": neighbors_payload
                }
                results.append(result)
                logger.info(f"Computed neighbors for {anomaly_date.strftime(DATE_FORMAT)}")
            except Exception as e:
                logger.warning(f"Error processing anomaly date {anomaly_date.strftime(DATE_FORMAT)}: {str(e)}")
                # Continue with other anomaly dates even if one fails
                continue

        return results

    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"Validation error : {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error : {str(e)}")
        raise HTTPException(status_code=500, detail="Internal server error")