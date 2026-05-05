# api/model/save_correlation_drivers.py
import uuid
from datetime import datetime
from typing import Dict, Any
from api.db.client import get_clickhouse_client

def store_trend_correlation_analysis(
    correlation_result: Dict[str, Any],
    site_id: int,
    metric: str,
    attribute_column: str
) -> int:
    """
    Saves driver analysis results to ClickHouse.
    Returns number of drivers saved.
    """
    now = datetime.now()
    trend_corr_result_id = str(uuid.uuid4())    
    driver_rows = []

    for item in correlation_result:
       # Parse and convert all dates from string → Date
        for drv in item["current_segment_drivers"]:
            driver_rows.append({
                'trend_corr_result_id': trend_corr_result_id,
                'site_id': site_id,
                'metric': metric,
                'attribute_name': attribute_column,  
                'prev_start_date': datetime.strptime(item["prev_start_date"], "%Y-%m-%d").date(),
                'start_date': datetime.strptime(item["start_date"], "%Y-%m-%d").date(),
                'end_date': datetime.strptime(item["end_date"], "%Y-%m-%d").date(),
                'category_name': drv["category"],             # raw ID (e.g. "2")
                'correlation': drv["correlation"], 
                'total_cat_in_segment': drv["total_in_category"],              
                'created_at': now
            })

    if len(driver_rows):
        client = get_clickhouse_client()
        client.execute(
            "INSERT INTO workflow_results.trend_correlation_analysis VALUES",
            driver_rows
        )