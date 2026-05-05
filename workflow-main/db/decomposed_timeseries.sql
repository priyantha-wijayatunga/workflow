CREATE TABLE workflow_results.decomposed_timeseries (
  result_id UUID,
  idsite UInt32,
  analysis_start_date Date,
  analysis_end_date Date,
  metric_name String,
  metric_value Float64,
  timeseries_date Date,                  
  trend Float64,
  resid Float64,               
  season Float64,              
  anomaly UInt8,
  change_point UInt8,                 
  created_at DateTime DEFAULT now(),
  train_start_date Date,
  train_end_date Date,
  denominator_metric String,
  denominator_metric_value Float64,
  models_metadata String
) ENGINE = ReplacingMergeTree
PARTITION BY toYYYYMM(timeseries_date)
ORDER BY (idsite, result_id, timeseries_date, metric_name);
