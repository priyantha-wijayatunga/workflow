
import pandas as pd


# Updated local implementation of the functions 
def get_normal_neighbors(anomaly_date=None, timeseries=None, limit=10):
    """
    Identifies the most "normal" neighboring dates around a given anomaly in a time series based on a
    combination of proximity in time and anomaly level.

    Parameters:
    -----------
    anomaly_date : str or pandas.Timestamp, optional
        The reference date of the anomaly from which to find neighboring dates.
        Must be provided in a format that can be parsed by pandas (e.g., 'YYYY-MM-DD').

    timeseries : pandas.DataFrame
        A DataFrame containing the time series data. The index must be datetime-like, and the DataFrame
        should include a 'resid' column (residuals or anomaly coefficients).

    limit : int, optional, default=10
        The number of nearest "normal" neighbors to return based on the combination of temporal distance
        and anomaly level.

    Returns:
    --------
    list or pandas.DataFrame
        Returns a list of the `limit` most normal neighboring dates around the
        `anomaly_date` based on the calculated metric.

    Notes:
    ------
    - The function calculates a "normal neighbor metric" for each date, which is a weighted combination of:
      - The temporal distance from `anomaly_date`, normalized by a `distance_coef`.
      - The anomaly level, normalized by the standard deviation of residuals, weighted by an `anomality_coef`.
    - The metric aims to balance both temporal proximity and how "normal" the residual value is compared to the
      standard deviation of the residuals.

    Example Usage:
    --------------
    get_normal_neighbors(anomaly_date='2024-10-01', timeseries=df, limit=5)
    # Returns list of pd.Timestamp objects, e.g., [Timestamp('2024-09-30'), ...]
    """

    if timeseries is None or anomaly_date is None:
        raise ValueError("Both anomaly_date and timeseries must be provided.")

    # Coefficients for weighting time distance and anomaly level
    distance_coef = 15
    anomality_coef = 1

    # Calculate temporal distance and normalized anomaly (residual) for each date
    timeseries['distance'] = abs(timeseries.index - pd.to_datetime(anomaly_date)).days
    std_dev = timeseries['resid'].std()
    if std_dev > 0:
        timeseries['anomality'] = timeseries['resid'].abs() / std_dev
    else:
        timeseries['anomality'] = 0.0

    # Filter data to only include dates within the distance threshold
    subset = timeseries.query('distance < @distance_coef').copy()

    # Calculate combined metric for proximity and anomaly level
    subset['normal_neighbor_metric'] = subset['distance'] / distance_coef + subset['anomality'] * anomality_coef

    # Return either the closest 'neighbors' dates or the full subset
    return list(subset.nsmallest(limit, 'normal_neighbor_metric').index)