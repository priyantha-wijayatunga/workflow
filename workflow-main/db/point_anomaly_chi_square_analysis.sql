CREATE TABLE workflow_results.point_anomaly_chi_square_analysis ( 
    chi_sq_result_id UUID,
    decompose_result_id UUID,
    idsite UInt32,
    metric_name String,
    anomaly_date Date,
    anomaly_count Float64,
    normal_prop Float64,
    expected_count Float64,
    attribute_name String,
    category_name String,
    diff_abs Float64,
    diff_perc Float64,
    p_value Float64,
    created_at DateTime DEFAULT now(),
    denominator_metric_name String,
    denominator_anomaly_value Float64,
    method String
)
ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(anomaly_date)
ORDER BY (idsite, chi_sq_result_id, anomaly_date, attribute_name, category_name)