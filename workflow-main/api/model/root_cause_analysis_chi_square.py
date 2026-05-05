import pandas as pd
import logging
from scipy.stats import chi2_contingency
from typing import List, Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def summary_from_aggregates(
    data: List[Dict[str, Any]],
) -> pd.DataFrame:
    """
    Build the summary DataFrame required for chi_square_anomaly_analysis from
    pre-aggregated counts. Callers fetch data externally and pass rows with
    dimension_value, anomaly_value, and normal_value per category.

    Parameters
    ----------
    data : list of dicts
        Each dict must have keys: dimension_value, anomaly_value, normal_value.

    Returns
    -------
    pd.DataFrame
        Same shape as produced by fetch_data_for_chi_square (without fetching).
    """
    if not data:
        return pd.DataFrame()

    df = pd.DataFrame(data)
    required = {"dimension_value", "anomaly_value", "normal_value"}
    if not required.issubset(df.columns):
        missing = required - set(df.columns)
        raise ValueError(f"aggregate rows must contain {required}; missing: {missing}")

    total_normal = df["normal_value"].sum()
    if total_normal == 0:
        return pd.DataFrame()

    df = df.copy()
    df["normal_prop"] = df["normal_value"] / total_normal
    total_anomaly = df["anomaly_value"].sum()
    if total_anomaly == 0:
        return pd.DataFrame()
    df["expected"] = df["normal_prop"] * total_anomaly
    df["difference"] = df["anomaly_value"] - df["expected"]

    return df

def root_cause_analysis_chi_square(
    df_summary,
    p_value_threshold=0.05,
    diff_threshold_ratio=0.02
):
    """
    Run Chi-square test to find significant anomalies between normal and anomaly periods.
    """
    total_anomalies = df_summary["anomaly_value"].sum()

    def calculate_p_value(row):
        observed = [
            [row["anomaly_value"], total_anomalies - row["anomaly_value"]],
            [row["expected"], total_anomalies - row["expected"]],
        ]
        _, p, _, _ = chi2_contingency(observed)
        return p

    df_summary["p_value"] = df_summary.apply(calculate_p_value, axis=1)

    diff_threshold = total_anomalies * diff_threshold_ratio

    df_significant = df_summary[
        (df_summary["p_value"] < p_value_threshold)
        & (df_summary["difference"].abs() > diff_threshold)
    ].copy()

    return df_significant
