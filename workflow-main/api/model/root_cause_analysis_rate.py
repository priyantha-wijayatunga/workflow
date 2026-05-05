import numpy as np
import scipy.stats as stats
from typing import List, Dict, Any
import pandas as pd

def z_test(b_base, v_base, b_anom, v_anom):
    p1 = b_base / v_base
    p2 = b_anom / v_anom

    p_pool = (b_base + b_anom) / (v_base + v_anom)
    se = np.sqrt(p_pool * (1 - p_pool) * (1/v_base + 1/v_anom))
    if se == 0:
        return None, 1.0, False

    z = (p2 - p1) / se
    p = 2 * (1 - stats.norm.cdf(abs(z)))
    return z, p, p < 0.05


def fisher_exact_test(b_base, v_base, b_anom, v_anom):
    table = [
        [b_base, v_base - b_base],
        [b_anom, v_anom - b_anom]
    ]
    _, p = stats.fisher_exact(table)
    return p, p < 0.05


def hybrid_test(
    b_base, v_base, b_anom, v_anom,
    large_threshold=5000
):
    if v_anom < large_threshold:
        p, sig = fisher_exact_test(b_base, v_base, b_anom, v_anom)
        return p, sig, "fisher"
    else:
        _, p, sig = z_test(b_base, v_base, b_anom, v_anom)
        return p, sig, "z_test"
 
def root_cause_analysis_rate(
    data: List[Dict[str, Any]],
    min_denominator: int,
    p_threshold: float,
    large_threshold: int,
) -> pd.DataFrame:
    """
    Root cause analysis for rate-based metrics using pre-aggregated counts.
    Callers pass rows with dimension_value, numerator_normal, denominator_normal,
    numerator_anomaly, denominator_anomaly per category (consistent with
    chi-square's anomaly_value / normal_value naming).

    Parameters
    ----------
    data : list of dicts
        Each dict must have: dimension_value, numerator_normal, denominator_normal,
        numerator_anomaly, denominator_anomaly.
    min_denominator : int
        Minimum denominator on anomaly day to include a category.
    p_threshold : float
        P-value threshold for significance.
    large_threshold : int
        Above this denominator use Z-test; below use Fisher exact.

    Returns
    -------
    pd.DataFrame
        dimension_value, baseline_rate, anomaly_rate, anomaly_value,
        denominator_anomaly_value, p_value, method.
    """
    required = {
        "dimension_value",
        "numerator_normal",
        "denominator_normal",
        "numerator_anomaly",
        "denominator_anomaly",
    }
    results = []

    for idx, r in enumerate(data):
        missing = required - set(r.keys())
        if missing:
            raise ValueError(f"row {idx} missing required keys: {missing}")
        dimension_value = r["dimension_value"]
        try:
            numerator_normal = int(r["numerator_normal"])
            denominator_normal = int(r["denominator_normal"])
            numerator_anomaly = int(r["numerator_anomaly"])
            denominator_anomaly = int(r["denominator_anomaly"])
        except (TypeError, ValueError) as e:
            raise ValueError(f"invalid numeric value for '{dimension_value}': {e}")

        if denominator_anomaly < min_denominator:
            continue

        p_value, is_significant, method = hybrid_test(
            numerator_normal,
            denominator_normal,
            numerator_anomaly,
            denominator_anomaly,
            large_threshold=large_threshold,
        )

        if not is_significant or p_value >= p_threshold:
            continue

        rate_base = (
            (numerator_normal / denominator_normal * 100)
            if denominator_normal > 0
            else 0
        )
        rate_anom = numerator_anomaly / denominator_anomaly * 100

        results.append({
            "dimension_value": dimension_value,
            "baseline_rate": round(rate_base, 3),
            "anomaly_rate": round(rate_anom, 3),
            "anomaly_value": numerator_anomaly,
            "denominator_anomaly_value": denominator_anomaly,
            "p_value": p_value,
            "method": method,
        })

    df_result = pd.DataFrame(results)
    if not df_result.empty:
        df_result = df_result.reset_index(drop=True)
    return df_result
