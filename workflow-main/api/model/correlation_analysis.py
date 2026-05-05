import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from api.db.fetch_top_categories import fetch_top_categories
from api.db.fetch_daily_category_statistics import fetch_daily_category_statistics
import logging

logger = logging.getLogger(__name__)

def compute_correlation(
    daily_data: List[Dict],
    denominator_metric: Optional[str] = None,
    min_correlation: float = None
) -> List[Dict]:


    if len(daily_data) < 5:
        return []

    if min_correlation is None:
        min_correlation = 0.1

    df = pd.DataFrame(daily_data)
    df['d'] = pd.to_datetime(df['d'])

    # Compute metric values
    if denominator_metric:
        df["cat_total"] = df["cat_metric"] / df["cat_den"].replace(0, np.nan)
        df["site_total"] = df["site_metric"] / df["site_den"].replace(0, np.nan)
    else:
        df["cat_total"] = df["cat_metric"]
        df["site_total"] = df["site_metric"]
    # Aggregate by date + category
    grouped = df.groupby(['d', 'cat']).agg({
        'cat_total': 'sum',
        'site_total': 'first'
    }).reset_index()

    # Pivot categories
    pivot = grouped.pivot(index='d', columns='cat', values='cat_total').fillna(0)
    total_series = grouped.groupby('d')['site_total'].first()

    # Compute proportions
    prop = pivot.div(total_series.replace(0, np.nan), axis=0)    

    results = []    

    for cat in pivot.columns:
        corr = prop[cat].corr(total_series)
        total_in_category = df[df["cat"] == cat]["cat_metric"].sum()
        if pd.isna(corr) or abs(corr) < min_correlation:
            continue

        results.append({
            "category": str(cat),
            "correlation": round(float(corr), 6),
            "total_in_category": int(total_in_category),
            "rank": 0
        })


    # Sort by absolute correlation strength
    results.sort(key=lambda x: abs(x["correlation"]), reverse=True)


    # Assign rank
    for i, item in enumerate(results):
        item["rank"] = i + 1

    return results

def correlation_analysis(
    prev_start_date: str,
    start_date: str,
    end_date: str,
    site_id: int,
    metric: str = "visits",
    denominator_metric: Optional[str] = None,
    dimensions: str = "referrerType",
    top_n: int = 10,
    min_correlation_threshold: float = None
) -> Dict:
    
    # 1. Get top categories from the combined period (prev + curr)
    top_combined = fetch_top_categories(
        site_id=site_id,
        metric=metric,
        denominator_metric=denominator_metric,
        dimensions=dimensions,
        start_date=prev_start_date,
        end_date=end_date,
        top_n=top_n
    )

    drivers = []

    if top_combined:
        # 2. Get daily data only for the CURRENT segment
        categories=top_combined
        daily_curr = fetch_daily_category_statistics(
            site_id=site_id,
            metric=metric,
            denominator_metric=denominator_metric,
            dimensions=dimensions,
            start_date=start_date,
            end_date=end_date,
            categories=categories
        )

        # 3. Compute correlation (drivers)
        drivers = compute_correlation(daily_curr, denominator_metric=denominator_metric, min_correlation=min_correlation_threshold)

    return {
        "idsite": site_id,
        "metric": metric,
        "denominator_metric": denominator_metric,
        "dimensions": dimensions,
        "prev_start_date": prev_start_date,
        "start_date": start_date,
        "end_date": end_date,
        "top_combined": top_combined,
        "current_segment_drivers": drivers,
    }