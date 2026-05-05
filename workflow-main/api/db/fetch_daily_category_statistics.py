# api/model/daily_category_data.py
from typing import List, Dict, Any
from typing import List,Optional
from api.services.extellio import get_base_query
import requests



# Configure logging with detailed formatting

ex_api = get_base_query()

def fetch_daily_category_statistics(
    site_id: int,
    metric: str,
    denominator_metric: Optional[str],
    dimensions: str,
    start_date: str,
    end_date: str,
    categories: List[str],
) -> List[Dict[str, Any]]:

    if not categories:
        raise ValueError("No categories provided")
        

    filtered_categories = [c for c in categories if c and str(c).lower() != "other"]

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ex_api['APIKEY']}",
    }

    # =====================================================
    # 1️⃣ Fetch site-wide daily totals
    # =====================================================
    site_totals_by_day = {}

    try:
        metrics_to_fetch = [metric]
        if denominator_metric:
            metrics_to_fetch.append(denominator_metric)

        site_query_vars = {
            "idsite": site_id,
            "metrics": metrics_to_fetch,
            "dimensions": [],
            "startDate": start_date,
            "endDate": end_date,
            "timeGranularity": "DAY",
            "limit": 1000,
        }

        resp = requests.post(
            ex_api["GRAPHQL_URL"],
            json={"query": ex_api["BASE_QUERY"], "variables": site_query_vars},
            headers=headers,
            timeout=60
        )
        resp.raise_for_status()
        json_data = resp.json()

        rows = json_data.get("data", {}).get("results", []) or []

        for segment in rows:
            for r in segment.get("data", []) or []:
                date = r.get("date")
                if not date:
                    continue

                site_totals_by_day[date] = {
                    metric: float(r.get(metric, 0))
                }
                if denominator_metric:
                    site_totals_by_day[date][denominator_metric] = float(r.get(denominator_metric, 0))

    except requests.exceptions.Timeout:
        raise ValueError("API request timeout: Extellio GraphQL service did not respond within 30 seconds")
    except requests.exceptions.RequestException as e:
        raise ValueError(f"Failed to fetch site totals - API error: {type(e).__name__}: {e}")
    except Exception as e:
        raise ValueError(f"Failed to fetch site totals: {e}")

    # =====================================================
    # 2️⃣ Category fetch function
    # =====================================================
    def fetch_single_category(category_value: Any) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []

        try:
            filters = {
                "combinator": "and",
                "rules": [
                    {
                        "field": dimensions,
                        "operator": "in",
                        "value": [str(category_value)],
                    }
                ],
            }

            metrics_to_fetch = [metric]
            if denominator_metric:
                metrics_to_fetch.append(denominator_metric)

            cat_query_vars = {
                "idsite": site_id,
                "metrics": metrics_to_fetch,
                "dimensions": [dimensions],
                "startDate": start_date,
                "endDate": end_date,
                "timeGranularity": "DAY",
                "limit": 1000,
                "filters": filters,
            }

            resp = requests.post(
                ex_api["GRAPHQL_URL"],
                json={"query": ex_api["BASE_QUERY"], "variables": cat_query_vars},
                headers=headers,
                timeout=60
            )
            resp.raise_for_status()
            json_data = resp.json()

            if "errors" in json_data:
                raise ValueError(f"GraphQL error for {category_value}: {json_data['errors']}")

            rows = json_data.get("data", {}).get("results", []) or []

            for segment in rows:
                for row in segment.get("data", []) or []:
                    if not isinstance(row, dict):
                        continue

                    date = row.get("date")
                    if not date:
                        continue

                    # category values
                    cat_metric = float(row.get(metric, 0))
                    cat_den = float(row.get(denominator_metric, 0)) if denominator_metric else None

                    # site values
                    site_day = site_totals_by_day.get(date, {})
                    site_metric = site_day.get(metric, 0)
                    site_den = site_day.get(denominator_metric, None)

                    # compute rate if needed
                    results.append({
                        "d": date,
                        "cat": str(category_value),

                        # raw numbers
                        "cat_metric": cat_metric,
                        "cat_den": cat_den,
                        "site_metric": site_metric,
                        "site_den": site_den,
                    })

                    

            return results

        except requests.exceptions.Timeout:
            raise ValueError(f"API request timeout for category '{category_value}': Extellio GraphQL service did not respond within 30 seconds")
        except requests.exceptions.RequestException as e:
            raise ValueError(f"Failed category {category_value} - API error: {type(e).__name__}: {e}")
        except Exception as e:
            raise ValueError(f"Failed category {category_value}: {e}")

    # =====================================================
    # 3️⃣ Sequential Execution
    # =====================================================
    all_results: List[Dict[str, Any]] = []

    for cat in filtered_categories:
        all_results.extend(fetch_single_category(cat) or [])

    all_results.sort(key=lambda x: (x["d"], x["cat"]))
    return all_results
