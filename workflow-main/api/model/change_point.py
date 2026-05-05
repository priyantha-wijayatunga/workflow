from typing import List, Dict, Any
import pandas as pd
import ruptures as rpt
import numpy as np

def get_change_point_dates(decompose_result: List[Dict[str, Any]]) -> List[str]:
    """
    Build segments and pairs from decompose result using the change_point property.
    
    Parameters:
    - decompose_result: List of dicts with 'date' and 'change_point' (and optionally 'trend')
    
    Returns:
    - list[dict[str, str]]
    """
    if not decompose_result:
        raise ValueError("Decompose result is empty")
    
    # Convert to DataFrame
    df = pd.DataFrame(decompose_result)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')
    
    # Extract change point dates and trend values
    change_point_dates = []
    
    # Check if change_point exists and is boolean/int
    if 'change_point' not in df.columns:
        raise ValueError("Decompose result must contain 'change_point' property")
    
    # Filter rows where change_point is True (or 1)
    change_point_rows = df[df['change_point'].astype(bool)]
    
    for _, row in change_point_rows.iterrows():
        change_point_dates.append(row['date'].strftime('%Y-%m-%d'))
    
    # Get start and end dates from the full dataset
    start_date = df['date'].min().strftime('%Y-%m-%d')
    end_date = df['date'].max().strftime('%Y-%m-%d')

    return [start_date] + change_point_dates + [end_date]

def find_change_points(
    data: pd.DataFrame,
    pen: float,
    model: str,
    min_size: int,
    jump: int
):
    """
    Detect change points in the 'trend' component of a decomposed time series using the ruptures library.

    Parameters
    ----------
    data : pd.DataFrame
        DataFrame containing a 'trend' column with numeric values.
    pen : float, optional
        Penalty value for change point detection (higher = fewer change points).
    model : str, default="l2"
        Model used by the ruptures algorithm.
    min_size : int, default=10
        Minimum segment length.
    jump : int, default=5
        Step size for algorithm.

    Returns
    -------
    list
        List of detected change point indices (1-based indices as per ruptures library).
    """
    if "trend" not in data.columns:
        raise ValueError("Input DataFrame must contain a 'trend' column.")
    if data.empty:
        raise ValueError("Input DataFrame is empty.")

    trend_values = data["trend"].values
    
    # Check for non-positive values (log requires positive input)
    if np.any(trend_values <= 0):
        non_positive_count = np.sum(trend_values <= 0)
        non_positive_indices = np.where(trend_values <= 0)[0]
        raise ValueError(
            f"Cannot apply log transformation: {non_positive_count} non-positive trend values detected "
            f"(indices: {non_positive_indices[:5]}{'...' if non_positive_count > 5 else ''}). "
            f"Trend component must contain strictly positive values for change point detection."
        )
    
    # Check for NaN values
    if np.any(np.isnan(trend_values)):
        nan_count = np.sum(np.isnan(trend_values))
        raise ValueError(f"Cannot apply log transformation: {nan_count} NaN values detected in trend component.")
    
    # Safe log transformation (values are guaranteed positive at this point)
    log_trend = np.log(trend_values)
    trend_data = log_trend.reshape(-1, 1)

    algo = rpt.Pelt(model=model, min_size=min_size, jump=jump)
    change_points = algo.fit(trend_data).predict(pen=pen)
    change_point_indices = [cp for cp in change_points if cp < len(data)]

    return change_point_indices

