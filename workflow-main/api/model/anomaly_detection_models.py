import pandas as pd
import numpy as np
import time
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import tensorflow as tf
from statsmodels import robust 


def ensure_datetime_index(df):
    if "date" in df.columns:
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date")
    if not isinstance(df.index, pd.DatetimeIndex):
        raise ValueError("DataFrame must be datetime indexed")
    return df.sort_index()

# -------------------------- EXPERT UTILITIES --------------------------
def engineer_expert_features(df):
    df = df.copy()
    # Velocity: Shock detection
    df['resid_velocity'] = df['resid'].diff().fillna(0)
    # Volatility: Adaptive noise 
    df['resid_volatility'] = df['resid'].rolling(window=7, min_periods=1).std().fillna(0)
    return df

def model_result(df, anom_col, score_col):
    out = df[[anom_col, score_col]].copy()
    out.index = pd.to_datetime(out.index)
    return out

def auto_signum_detector(residuals , config):

    window = config.window_size
    base_k = config.base_k

    residuals = np.asarray(residuals)
    n = len(residuals)
    scores = np.zeros(n)
    flags = np.zeros(n, dtype=bool)
    for i in range(n):
        start = max(0, i - window)
        window_res = residuals[start:i+1]
        med = np.median(window_res)
        mad = np.median(np.abs(window_res - med))
        if mad < 1e-12: continue
        z = (residuals[i] - med) / (1.4826 * mad + 1e-12)
        scores[i] = abs(z)
        local_vol = np.std(window_res)
        adaptive_k = base_k * (1 + 0.3 * local_vol / (mad + 1e-8))
        if scores[i] > adaptive_k:
            flags[i] = True
    return flags, scores

def auto_signum_model(df_train, df_analysis, config):
    recent_train = df_train.iloc[-40:]
    combined_resid = pd.concat([recent_train, df_analysis])["resid"].values
    flags, scores = auto_signum_detector(combined_resid, config=config["auto_signum"])
    results = df_analysis.copy()
    results["anom_auto"] = flags[len(recent_train):]
    results["score_auto"] = scores[len(recent_train):]
    return model_result(results, "anom_auto", "score_auto")

def autoencoder_model(df_train, df_analysis, config):
    params = config["auto_encoder"]

    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    # Extract residuals
    train_resid = df_train["resid"].values.reshape(-1, 1)
    test_resid = df_analysis["resid"].values.reshape(-1, 1)

    # Scale using train only (important!)
    scaler = MinMaxScaler()
    X_train = scaler.fit_transform(train_resid)
    X_test = scaler.transform(test_resid)

    # Build model
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(1,)),
        tf.keras.layers.Dense(params.hidden1, activation="relu"),
        tf.keras.layers.Dense(params.hidden2, activation="relu"),
        tf.keras.layers.Dense(params.hidden1, activation="relu"),
        tf.keras.layers.Dense(1, activation="linear"),
    ])

    model.compile(optimizer="adam", loss="mse")

    # Train on TRAIN ONLY
    model.fit(
        X_train,
        X_train,
        epochs=params.epochs,
        batch_size=params.batch_size,
        validation_split=0.1,
        shuffle=True,
        verbose=0
    )

    # Reconstruction errors
    train_recon = model.predict(X_train, verbose=0)
    test_recon = model.predict(X_test, verbose=0)

    train_err = np.mean(np.abs(X_train - train_recon), axis=1)
    test_err = np.mean(np.abs(X_test - test_recon), axis=1)

    # Threshold learned from TRAIN distribution
    threshold = np.percentile(train_err, params.train_percentile)

    df = df_analysis.copy()
    df["score_autoenc"] = test_err
    df["anom_autoenc"] = test_err > threshold

    return model_result(df, "anom_autoenc", "score_autoenc")

def enhanced_zscore_model(df_train, df_analysis, config):

    param = config["enhanced_zscore"]
    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    med = df_train["resid"].median()
    mad = robust.mad(df_train["resid"]) or df_train["resid"].std()
    scale = 1.4826 * mad + 1e-12

    df = df_analysis.copy()
    df["score_enhanced"] = np.abs(df["resid"] - med) / scale
    df["anom_enhanced"] = df["score_enhanced"] > param.threshold
    
    return model_result(df, "anom_enhanced", "score_enhanced")

def isolation_forest_model(df_train, df_analysis, config):
    feats = ["resid", "resid_velocity", "resid_volatility"]
    params = config["isolation_forest"]
    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    scaler = StandardScaler().fit(df_train[feats].fillna(0))
    X_train = scaler.transform(df_train[feats].fillna(0))
    X_test = scaler.transform(df_analysis[feats].fillna(0))

    iso = IsolationForest(n_estimators=params.n_estimators, contamination=params.contamination, random_state=params.random_state)
    iso.fit(X_train)

    score = -iso.decision_function(X_test)
    thresh = np.percentile(-iso.decision_function(X_train), params.train_percentile)
    df = df_analysis.copy()
    df["score_iso"] = score
    df["anom_iso"] = score > thresh

    return model_result(df, "anom_iso", "score_iso")

def lof_model(df_train, df_analysis, config):
    """
    Local Outlier Factor (novelty mode)
    """

    feats = ["resid", "resid_velocity", "resid_volatility"]
    params = config["lof"]
    
    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    X_train = df_train[feats].fillna(0).values
    X_test = df_analysis[feats].fillna(0).values

    scaler = StandardScaler().fit(X_train)
    X_train_s = scaler.transform(X_train)
    X_test_s = scaler.transform(X_test)

    lof = LocalOutlierFactor(
        n_neighbors=params.n_neighbors,
        contamination=params.contamination,
        novelty=True
    )
    lof.fit(X_train_s)

    score_test = -lof.decision_function(X_test_s)
    score_train = -lof.decision_function(X_train_s)

    threshold = np.percentile(score_train, params.train_percentile)

    df = df_analysis.copy()
    df["score_lof"] = score_test
    df["anom_lof"] = score_test > threshold

    return model_result(df, "anom_lof", "score_lof")


def ocsvm_model(df_train, df_analysis, config):
    """
    One-Class SVM with RBF kernel
    """

    feats = ["resid", "resid_velocity", "resid_volatility"]
    params = config["ocsvm"]

    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    X_train = df_train[feats].fillna(0).values
    X_test = df_analysis[feats].fillna(0).values

    scaler = StandardScaler().fit(X_train)
    X_train_s = scaler.transform(X_train)
    X_test_s = scaler.transform(X_test)

    svm = OneClassSVM(
        kernel=params.kernel,
        gamma=params.gamma,
        nu=params.nu
    )
    svm.fit(X_train_s)

    score_test = -svm.decision_function(X_test_s)
    score_train = -svm.decision_function(X_train_s)

    threshold = np.percentile(score_train, params.train_percentile)

    df = df_analysis.copy()
    df["score_rbf"] = score_test
    df["anom_rbf"] = score_test > threshold

    return model_result(df, "anom_rbf", "score_rbf")

def cluster_anomaly_events(df, score_col, is_anomaly_col, gap_days=1):
    anoms = df[df[is_anomaly_col]].copy()
    if len(anoms) == 0:
        return pd.DataFrame()
    anoms = anoms.sort_values("date").reset_index(drop=True)
    events = []
    current = [anoms.index[0]]
    for i in range(1, len(anoms)):
        if (anoms.loc[i, "date"] - anoms.loc[i-1, "date"]).days <= gap_days and \
           np.sign(anoms.loc[i, "direction"]) == np.sign(anoms.loc[current[0], "direction"]):
            current.append(anoms.index[i])
        else:
            events.append(current)
            current = [anoms.index[i]]
    events.append(current)

    summary = []
    for eid, idxs in enumerate(events, 1):
        group = anoms.loc[idxs]
        summary.append({
            "event_id": eid,
            "start_date": group["date"].min(),
            "peak_date": group.loc[group[score_col].idxmax(), "date"],
            "end_date": group["date"].max(),
            "duration_days": (group["date"].max() - group["date"].min()).days + 1,
            "direction": np.sign(group["direction"].iloc[0])
        })
    return pd.DataFrame(summary)

def run_ensemble(df_train, df_analysis, config):
    df_train = ensure_datetime_index(df_train)
    df_analysis = ensure_datetime_index(df_analysis)

    if "direction" not in df_train.columns:
        if "resid" not in df_train.columns:
            raise ValueError("df_train missing 'resid', cannot compute direction")
        df_train["direction"] = np.sign(df_train["resid"])

    if "direction" not in df_analysis.columns:
        if "resid" not in df_analysis.columns:
            raise ValueError("df_analysis missing 'resid', cannot compute direction")
        df_analysis["direction"] = np.sign(df_analysis["resid"])
    

    ensemble = df_analysis.copy()
    params = config["ensemble"]
    df_train = engineer_expert_features(df_train)
    df_analysis = engineer_expert_features(df_analysis)

    model_fns = {
        "auto_signum": auto_signum_model,
        "enhanced_zscore": enhanced_zscore_model,
        "isolation_forest": isolation_forest_model,
        "lof": lof_model,
        "ocsvm": ocsvm_model,
        "auto_encoder": autoencoder_model
    }

    model_names = config["anomaly_detection_models"]
    model_timings = {}

    for name in model_names:
        fn = model_fns[name]
        start = time.perf_counter()
        try:
            out = fn(df_train, df_analysis, config=config)
            ensemble = ensemble.join(out, how="left")      
        except Exception as e:
            print(f"⚠️ Model {name} failed: {e}")
        finally:
            model_timings[name] = time.perf_counter() - start

    anom_cols = [c for c in ensemble.columns if c.startswith("anom_")]
    score_cols = [c for c in ensemble.columns if c.startswith("score_")]

    # Map internal anom_* column names to API model names
    # anom_col_to_model = {
    #     "anom_auto": "auto_signum",
    #     "anom_enhanced": "enhanced_zscore",
    #     "anom_iso": "isolation_forest",
    #     "anom_lof": "lof",
    #     "anom_rbf": "ocsvm",
    #     "anom_autoenc": "auto_encoder",
    # }

    # for c in anom_cols:
    #     ensemble[c] = ensemble[c].astype(bool)
                
    # --- Build unified anomaly + score before clustering ---
    num_models = len(model_names)
    if num_models == 1:
        # Single model case → use raw model output
        single_anom_col = anom_cols[0]
        single_score_col = score_cols[0]

        ensemble["before_cluster_anomaly"] = ensemble[single_anom_col].astype(bool)
        ensemble["total_score"] = ensemble[single_score_col]

    else:
        # Multiple models → ensemble logic
        ensemble["votes"] = ensemble[anom_cols].sum(axis=1)
        ensemble["total_score"] = ensemble[score_cols].sum(axis=1)
        ensemble["before_cluster_anomaly"] = (
            ensemble["total_score"] >= np.percentile(ensemble["total_score"], params.score_percentile)
        )
        
    # --- EVENT CLUSTERING ---
    tmp = ensemble.copy().reset_index()

    if "date" not in tmp.columns:
        tmp.rename(columns={"index": "date"}, inplace=True)

    if "direction" not in tmp.columns:
        tmp["direction"] = np.sign(tmp["resid"])

    events = cluster_anomaly_events(
        df=tmp,
        score_col="total_score",
        is_anomaly_col="before_cluster_anomaly",
        gap_days=1
    )   

    ensemble["anomaly"] = False

    if not events.empty:
        ensemble.loc[
            ensemble.index.isin(events["peak_date"]),
            "anomaly"
        ] = True

    return (ensemble, model_timings)
