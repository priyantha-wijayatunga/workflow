# app/write/store_point_anomaly_chi_squared_results.py
import uuid
from datetime import datetime
import pandas as pd
from api.db.client import get_clickhouse_client


def store_point_anomaly_chi_square_results(
    metric_name: str, 
    chi_sq_output: dict,
    anomaly_date: str,
    site_id: int,
    decompose_result_id: str = None,
    denominator_metric: str = None
):
    """
    Store chi-squared analysis results into ClickHouse table:
    workflow_results.point_anomaly_chi_squared_analysis.

    Parameters
    ----------
    metric_name : str
        The metric analyzed (e.g. "pageviews", "sessions").
    chi_sq_output : dict
        Dict with "significant_differences" key (attribute -> list of records)
    anomaly_date : str
        Anomaly date in YYYY-MM-DD format
    site_id : int
        Site ID
    decompose_result_id : str, optional
        Decompose result ID
    """
    client = get_clickhouse_client()
    try:
        rows = []
        
        sig_diff = chi_sq_output.get("significant_differences", {})
        if not sig_diff:
            print("No significant differences found, nothing to insert.")
            return {"rows_inserted": 0}
        
        # Generate a single analysis_id for this anomaly
        analysis_id = str(uuid.uuid4())
        
        try:
            anomaly_date_obj = pd.to_datetime(anomaly_date).date()
        except (ValueError, TypeError) as e:
            print(f"Invalid anomaly_date format: {anomaly_date}")
            return {"rows_inserted": 0}
        
        # Process each attribute's records
        for attribute_name, records in sig_diff.items():
            for rec in records:
                try:
                                            
                    rows.append((
                        analysis_id,                      # chi_sq_result_id
                        decompose_result_id,              # decompose_result_id
                        int(site_id),                     # idsite
                        metric_name,                      # metric_name
                        anomaly_date_obj,                 # anomaly_date
                        float(rec.get("anomaly_value", 0)),
                        float(rec.get("normal_prop", 0)),
                        float(rec.get("expected", 0)),    # expected_count
                        rec.get("attribute_name", attribute_name),
                        str(rec.get("category_name", "")),
                        float(rec.get("diff_abs", 0)),
                        float(rec.get("diff_perc", 0)),
                        float(rec.get("p_value", 0)),
                        str(rec.get("denominator_metric_name", "")),
                        float(rec.get("denominator_anomaly_value", 0)),
                        str(rec.get("method", ""))
                    ))
                    
                except (ValueError, TypeError) as e:
                    print(f"Skipping record due to data conversion error: {e}. Record: {rec}")
                    continue

        if not rows:
            print("No valid rows extracted, nothing to insert.")
            return {"rows_inserted": 0}

        # Insert into ClickHouse
        client.execute(
            """
            INSERT INTO workflow_results.point_anomaly_chi_square_analysis
            (
                chi_sq_result_id,
                decompose_result_id,
                idsite,
                metric_name,
                anomaly_date,
                anomaly_count,
                normal_prop,
                expected_count,
                attribute_name,
                category_name,
                diff_abs,
                diff_perc,
                p_value,
                denominator_metric_name,
                denominator_anomaly_value,
                method
            ) VALUES
            """,
            rows
        )

        print(f"Inserted {len(rows)} rows successfully.")
        return {"rows_inserted": len(rows)}

    except Exception as e:
        print(f"Error storing chi-squared results: {e}")
        raise
    finally:
        client.disconnect()
