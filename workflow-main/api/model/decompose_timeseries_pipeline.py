import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import MSTL
from prophet import Prophet

# ─────────────────────────────────────────────
# Preprocessing
# ─────────────────────────────────────────────
def preprocess_rate_metric(df, metric, denominator_metric):
    """Here we preprocess a rate metric by applying the arcsine square root transformation.
    Args: df (DataFrame), metric (str), denominator_metric (str)
    Returns: DataFrame with additional columns for transformed metric
    inputs:
    - df: DataFrame with 'date', metric, and denominator_metric
    - metric: name of the rate metric column (numerator)
    - denom_col: name of the denominator column 
    example: metric='bounces', denominator_metric='visits' for bounce rate"""

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    #here we ensure denom_col is at least 1 to avoid division by zero
    df["d"] = df[denominator_metric].clip(lower=1)
    df["p"] = df[metric] / df["d"]
    eps = 0.5 / df["d"]
    df["p_adj"] = df["p"].clip(lower=eps, upper=1 - eps)
    # Apply arcsine square root transformation(variance stabilizes -> sig)  
    df["signal"] = np.arcsin(np.sqrt(df["p_adj"]))   
    return df

def preprocess_value_metric(df, metric):
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").set_index("date")
    df[metric] = pd.to_numeric(df[metric], errors="coerce")
    df = df.dropna(subset=[metric])
    # Apply transform (variance stabilizes -> sig) to value type metric like visits (not denominator)
    df["signal"] = np.log1p(df[metric])
    return df

# ─────────────────────────────────────────────
# Decomposition
# ─────────────────────────────────────────────
def mstl_decompose(df, options):    
    
    mstl = MSTL(df["signal"], periods=[options.seasonal_period])
    res = mstl.fit()
    df = df.copy()
    df["trend"] = res.trend
    df["season"] = res.seasonal
    df["fitted_asin"] = res.trend + res.seasonal
    df["resid"] = df["signal"] - df["fitted_asin"]
    df["direction"] = np.sign(df["resid"])  
    return df

def prophet_decompose(df, options):
    # Prophet expects ds, y
    prophet_df = (
        df[["signal"]]
        .reset_index()
        .rename(columns={"date": "ds", "signal": "y"})
    )

    model = Prophet(
        yearly_seasonality=options.yearly_seasonality,
        weekly_seasonality=options.weekly_seasonality,
        daily_seasonality=options.daily_seasonality,
        changepoint_prior_scale=options.changepoint_prior_scale,
        changepoint_range=options.changepoint_range,
        n_changepoints=options.n_changepoints
    )

    model.add_seasonality(name="monthly", period=30.5, fourier_order=6)

    model.fit(prophet_df)
    forecast = model.predict(prophet_df)

    # Extract components
    df["trend"] = forecast["trend"].values
    df["season"] = (
        forecast.get("weekly", 0).values +
        forecast.get("monthly", 0).values
    )

    df["fitted"] = df["trend"] + df["season"]
    df["resid"] = df["signal"] - df["fitted"]
    df["resid"] = df["resid"].bfill().ffill()
    df["direction"] = np.sign(df["resid"])

    return df


# ─────────────────────────────────────────────
# Seasonality transfer
# ─────────────────────────────────────────────
def extract_weekly_seasonality(df_train, weeks=8):    
    recent = df_train.tail(weeks * 7)
    profile = (
        recent
        .groupby(recent.index.dayofweek)["season"]
        .mean()
        .reindex(range(7), fill_value=0)
    )
    return profile


def apply_seasonality(df, seasonal_profile):    
    df = df.copy()
    df["season"] = df.index.dayofweek.map(seasonal_profile)
    return df


# ─────────────────────────────────────────────
# Trend (causal) Exponentially Weighted Moving Average (EWMA)
# ─────────────────────────────────────────────
def estimate_causal_trend(df_analysis, last_train_trend, span=60):
    signal = df_analysis["signal"]

    # prepend last training trend as initial state
    extended = pd.concat(
        [pd.Series([last_train_trend], index=[signal.index[0] - pd.Timedelta(days=1)]),
         signal]
    )

    trend = extended.ewm(span=span, adjust=False).mean()
    return trend.iloc[1:]

# ─────────────────────────────────────────────
# Main pipeline (API entry)
# ─────────────────────────────────────────────
def decompose_timeseries_pipeline(
    df,
    metric,
    denominator_metric=None,
    decompose_model="prophet",
    mstl_options=None,
    prophet_options=None,
):
    if not denominator_metric: 
        df = preprocess_value_metric(df, metric)
    else:
        df = preprocess_rate_metric(df, metric, denominator_metric)
    
    # Choose model dynamically
    if decompose_model.lower() == "mstl":
        df = mstl_decompose(df, options=mstl_options)
    elif decompose_model.lower() == "prophet":
        df = prophet_decompose(df, options=prophet_options)  
    else:
        raise ValueError(f"Unknown model: {decompose_model}")

    seasonal_profile = extract_weekly_seasonality(df)
    df = apply_seasonality(df, seasonal_profile)
    
    df["trend"] = estimate_causal_trend(
        df,
        last_train_trend=df["trend"].iloc[-1],
    )

    df["fitted_asin"] = (
        df["trend"] + df["season"]
    )
    df["resid"] = (
        df["signal"] - df["fitted_asin"]
    )    

    if denominator_metric:
        df['trend'] = (np.sin(df["trend"])**2) * 100
    else:
        df['trend'] = np.exp(df['trend']) - 1

    output_columns = [metric, "trend", "resid", "season"]

    if denominator_metric:
        output_columns.insert(1, denominator_metric)

    return df[output_columns]
