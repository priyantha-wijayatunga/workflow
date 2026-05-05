# db/clickhouse_client.py
import uuid
import pandas as pd
import json
from api.db.client import get_clickhouse_client

# Model result columns (same keys as in anomaly_detection_models anom_col_to_model)
MODEL_COLUMNS = ["auto_signum", "enhanced_zscore", "isolation_forest", "lof", "ocsvm", "auto_encoder"]


def _models_metadata_json(row) -> str | None:
    """Build models_metadata JSON from per-model columns (no top-level 'metadata' key)."""
    data = {k: row[k] for k in MODEL_COLUMNS if k in row and row.get(k) is not None}
    return json.dumps(data) if data else None


def store_decomposed_timeseries(df: pd.DataFrame, site_id: int, metric: str):
    """
    Save decomposition results into workflow_results.decomposed_timeseries.
    """
    if df.empty:
        return {"result_id": None, "rows_inserted": 0}
    

    client = get_clickhouse_client()
    try:
        # Generate one result_id for this whole run
        result_id = str(uuid.uuid4())

        # Ensure datetime index
        df = df.copy()
        df.index = pd.to_datetime(df.index)

        # Rename columns  in case JSON used "seasonal"
        if "seasonal" in df.columns and "season" not in df.columns:
            df.rename(columns={"seasonal": "season"}, inplace=True)

        # Extract overall start/end dates
        start_date = df.index.min().date()
        end_date = df.index.max().date()

        # Build rows as tuples (must match column_names order)
        # Include change_point if it exists in the DataFrame
        has_change_point = "change_point" in df.columns
        
        if has_change_point:
            rows = [
                (
                    result_id,
                    site_id,
                    start_date,
                    end_date,
                    metric,                 # metric name (e.g., "total_visits")
                    float(row[metric]),     # metric value (the actual number, e.g., 5400)               
                    ts.date(),                 
                    float(row["trend"]),
                    float(row["resid"]),
                    float(row["season"]),
                    int(row["anomaly"]),
                    int(row["change_point"]),
                    row.get("train_start_date", None),
                    row.get("train_end_date", None),
                    row.get("denominator_metric", None),
                    float(row.get("denominator_metric_value", 0)),
                    _models_metadata_json(row),
                )
                for ts, row in df.iterrows()
            ]
        else:
            rows = [
                (
                    result_id,
                    site_id,
                    start_date,
                    end_date,
                    metric,                 # metric name (e.g., "total_visits")
                    float(row[metric]),     # metric value (the actual number, e.g., 5400)               
                    ts.date(),                 
                    float(row["trend"]),
                    float(row["resid"]),
                    float(row["season"]),
                    int(row["anomaly"]),
                    row.get("train_start_date", None),
                    row.get("train_end_date", None),
                    row.get("denominator_metric", None),
                    float(row.get("denominator_metric_value", 0)),
                    _models_metadata_json(row),
                )
                for ts, row in df.iterrows()
            ]
        
        # Build INSERT statement with or without change_point column
        if has_change_point:
            client.execute(
                """
                INSERT INTO workflow_results.decomposed_timeseries
                (
                    result_id, 
                    idsite, 
                    analysis_start_date, 
                    analysis_end_date, 
                    metric_name,
                    metric_value,
                    timeseries_date, 
                    trend, 
                    resid, 
                    season, 
                    anomaly,
                    change_point,
                    train_start_date,
                    train_end_date,
                    denominator_metric,
                    denominator_metric_value,
                    models_metadata
                )
                VALUES
                """,
                rows
            )
        else:
            client.execute(
                """
                INSERT INTO workflow_results.decomposed_timeseries
                (
                    result_id, 
                    idsite, 
                    analysis_start_date, 
                    analysis_end_date, 
                    metric_name,
                    metric_value,
                    timeseries_date, 
                    trend, 
                    resid, 
                    season, 
                    anomaly,
                    change_point,
                    train_start_date,
                    train_end_date,
                    denominator_metric, 
                    denominator_metric_value,
                    models_metadata
                )
                VALUES
                """,
                rows
            )
        return result_id
    finally:
        client.disconnect()
