# Point Anomaly Root Cause Analysis — Sequence Flow

**Endpoints (pre-aggregated data, one anomaly date + one dimension per call):**

- **Chi-square:** `POST /point-anomaly-root-cause-analysis/chi-square`
- **Rate-based:** `POST /point-anomaly-root-cause-analysis/rate`

Each request sends a **pre-aggregated data array** (one row per dimension value). The caller is responsible for: getting anomaly dates, fetching raw data per (anomaly_date, dimension), aggregating into the expected row shape, then calling the API. The API does analysis only: no fetch or store.

---

## Design principles

| Layer                 | Responsibility                                                                                                                                                   |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Model**             | Pure functions: one job each, only the data needed for that job. No I/O, no HTTP.                                                                                |
| **Endpoint**          | Validate request → run analysis on `data` → return `result`.                                                                                                       |
| **Caller / workflow** | Get decompose result, get anomaly dates, **for each dimension** fetch and aggregate data, call API once per (anomaly_date, dimension), optionally store.        |

---

## Full flow (including external steps)

The caller owns the loop over **anomaly dates** and over **dimensions**. For each (anomaly_date, dimension) it fetches raw data, aggregates it into the required row shape, and calls the API with `data` and `options`.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ EXTERNAL (caller / Dify / wrapper service)                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│ 1. Get decompose result                                                      │
│    → e.g. call decompose-timeseries API or load from cache                   │
│    → output: results (date, anomaly, resid), metadata (metric)              │
├─────────────────────────────────────────────────────────────────────────────┤
│ 2. Get anomaly dates from decompose result                                   │
│    → filter rows where anomaly == true → list of anomaly_date               │
├─────────────────────────────────────────────────────────────────────────────┤
│ 3. (Optional) Get normal neighbor dates per anomaly date                     │
│    → e.g. get-normal-neighbors API; used when fetching data                 │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
        ┌───────────────────────────────────────────┐
        │ FOR EACH anomaly_date                     │
        │   FOR EACH dimension                      │
        └───────────────────────────────────────────┘
                                    │
┌─────────────────────────────────────────────────────────────────────────────┐
│ EXTERNAL (per anomaly_date × dimension)                                       │
├─────────────────────────────────────────────────────────────────────────────┤
│ 4. Fetch raw data from external source (e.g. Extellio) for this date + dim   │
│    • Split into anomaly-period rows and normal-period rows                    │
│    • Chi-square: sum metric by dimension value → one row per value with      │
│      dimension_value, anomaly_value, normal_value                             │
│    • Rate: sum numerator and denominator by dimension value → one row per   │
│      value with dimension_value, numerator_normal, denominator_normal,       │
│      numerator_anomaly, denominator_anomaly                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│ 5. Build request: { "data": [ ...aggregated rows... ], "options": { ... } } │
│    • No dimension/metric/anomaly_date in body; analysis only.               │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┴───────────────┐
                    ▼                               ▼
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ Chi-square path               │   │ Rate path                     │
│ POST .../chi-square           │   │ POST .../rate                 │
├──────────────────────────────┤   ├──────────────────────────────┤
│ 6a. Validate: data non-empty │   │ 6b. Validate: data non-empty  │
│ 7a. summary_from_aggregates  │   │ 7b. root_cause_analysis_rate_ │
│     (data)                    │   │     from_aggregates(data,     │
│ 8a. chi_square_anomaly_       │   │     options)                  │
│     analysis(df_summary,      │   │ 8b. Return 200:               │
│     options)                  │   │     { "result": [ records ] } │
│ 9a. Return 200:               │   │                               │
│     { "result": [ records ] } │   │                               │
└──────────────────────────────┘   └──────────────────────────────┘
                    │                               │
                    └───────────────┬───────────────┘
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ EXTERNAL (per request, optional)                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│ 10. Store this (anomaly_date, dimension) analysis result                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                    Next (anomaly_date, dimension)
```

---

## Endpoints (pre-aggregated data each)

### Chi-square: `POST /point-anomaly-root-cause-analysis/chi-square`

| Step | Action                                                                 | On failure                                |
| ---- | ---------------------------------------------------------------------- | ----------------------------------------- |
| 1    | Validate: `data` non-empty.                                            | 400                                       |
| 2    | `summary_from_aggregates(data)` → DataFrame (requires dimension_value, anomaly_value, normal_value). | 400 if missing keys / invalid.            |
| 3    | `chi_square_anomaly_analysis(df_summary, options)` → significant rows. | Return `{ "result": [] }` if none.         |
| 4    | Return 200: `{ "result": [ records ] }`.                               |                                           |

**Request body:** `data`, `options`. Each element of `data` is a dict with:

- `dimension_value` — category label (e.g. page id)
- `anomaly_value` — metric sum over the anomaly period
- `normal_value` — metric sum over the normal/baseline period

`options`: `p_value_threshold` (default 0.05), `diff_threshold_ratio` (default 0.02).

**Response:** `{ "result": [ records ] }`. Each record has analysis fields (e.g. dimension_value, p_value, difference, expected). No labeling fields (anomaly_date, metric_name, etc.); the caller attaches those if needed.

---

### Rate: `POST /point-anomaly-root-cause-analysis/rate`

| Step | Action                                                                 | On failure                                |
| ---- | ---------------------------------------------------------------------- | ----------------------------------------- |
| 1    | Validate: `data` non-empty.                                            | 400                                       |
| 2    | `root_cause_analysis_rate_from_aggregates(data, options)` → significant rows. | Skip rows with denominator_anomaly < min_denominator; return only significant. |
| 3    | Return 200: `{ "result": [ records ] }`.                                |                                           |

**Request body:** `data`, `options`. Each element of `data` is a dict with (naming aligned with chi-square’s anomaly/normal):

- `dimension_value` — category label
- `numerator_normal` — numerator sum over normal/baseline period
- `denominator_normal` — denominator sum over normal period
- `numerator_anomaly` — numerator sum over anomaly period
- `denominator_anomaly` — denominator sum over anomaly period

`options`: `min_denominator` (default 50), `p_threshold` (default 0.05), `large_threshold` (default 5000; above this denominator use Z-test, below use Fisher exact).

**Response:** `{ "result": [ records ] }`. Each record has: dimension_value, baseline_rate, anomaly_rate, anomaly_value, denominator_anomaly_value, p_value, method. No labeling fields; caller adds context if needed.

---

## Model layer: pure functions

| Function                               | Inputs                                                                 | Single job                                                                                        |
| -------------------------------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `summary_from_aggregates`               | `data` (list of dicts with dimension_value, anomaly_value, normal_value) | Build summary DataFrame for chi-square.                                                           |
| `chi_square_anomaly_analysis`          | `df_summary`, `p_value_threshold`, `diff_threshold_ratio`              | Run chi-square test; return significant rows.                                                     |
| `root_cause_analysis_rate_from_aggregates` | `data` (rows with dimension_value, numerator_normal, denominator_normal, numerator_anomaly, denominator_anomaly), `min_denominator`, `p_threshold`, `large_threshold` | Run Fisher/Z-test on rates; return significant rows (baseline_rate, anomaly_rate, p_value, method). |

Aggregation from raw date-level data is done **outside** the API (by the caller or an upstream service). The model layer only accepts pre-aggregated rows.

---

## Data shape: what the caller must provide

Input to both endpoints is a list of **aggregated** rows (one per dimension value). Raw Extellio-style data (date + dimension + metric per row) is fetched and aggregated by the caller before calling the API.

- **Chi-square:** Each row must have `dimension_value`, `anomaly_value`, `normal_value`. The caller sums the metric over the anomaly period and over the normal period per dimension value and passes those sums.
- **Rate:** Each row must have `dimension_value`, `numerator_normal`, `denominator_normal`, `numerator_anomaly`, `denominator_anomaly`. The caller sums numerator and denominator over normal and anomaly periods per dimension value and passes those sums.

---

## Flow diagram (summary)

```
External: get decompose → get anomaly_dates
                │
                ▼
        FOR EACH anomaly_date
                │
                ▼
        FOR EACH dimension
                │
                ├── External: fetch raw data; aggregate by dimension value
                │   → Chi-square: rows with dimension_value, anomaly_value, normal_value
                │   → Rate: rows with dimension_value, numerator_normal, denominator_normal,
                │            numerator_anomaly, denominator_anomaly
                │
                ├── Chi-square?  POST .../chi-square  with { "data": [...], "options": {...} }
                │
                └── Rate?        POST .../rate  with { "data": [...], "options": {...} }
                │
                ▼
        External: (optional) store result for this (anomaly_date, dimension)
                │
                ▼
        Next (anomaly_date, dimension)
```
