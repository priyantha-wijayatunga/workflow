
CREATE TABLE workflow_results.trend_correlation_analysis (
  `trend_corr_result_id` UUID ,
  `site_id` Int32,
  `metric` String,
  `attribute_name` String,
  `prev_start_date` Date,
  `start_date` Date,
  `end_date` Date,
  `category_name` String,
  `correlation` Float64,
  `total_cat_in_segment` Int64,
  `created_at` DateTime 
) ENGINE = ReplacingMergeTree
PARTITION BY
  toYYYYMM (start_date)
ORDER BY
  (
    site_id,
    trend_corr_result_id,
    attribute_name,
    category_name,
    prev_start_date,
    start_date,
    end_date    
  ) 