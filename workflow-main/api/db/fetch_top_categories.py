import logging
from typing import List,Optional
from api.services.extellio import get_base_query
import requests
import pandas as pd
import numpy as np


# Configure logging with detailed formatting
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

ex_api = get_base_query()

def fetch_top_categories(
    site_id: int,
    start_date: str,
    end_date: str,
    metric: str,
    dimensions: str,
    denominator_metric: Optional[str] = None,
    top_n: int = 10,
) -> List[str]:

    #  metrics to fetch
    metrics_to_fetch = [metric]
    if denominator_metric:
        metrics_to_fetch.append(denominator_metric)

    variables = {
        "idsite": site_id,
        "metrics": metrics_to_fetch,
        "dimensions": [dimensions],
        "startDate": start_date,
        "endDate": end_date,
        "limit": 1000,
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ex_api['APIKEY']}",
    }

    try:
        response = requests.post(ex_api["GRAPHQL_URL"], json={"query": ex_api["BASE_QUERY"], "variables": variables}, headers=headers)
        response.raise_for_status()
        json_data = response.json()

        rows = json_data["data"]["results"][0]["data"]

        df = pd.DataFrame(rows)

        # Compute rate if needed
        if denominator_metric:
            df["value"] = df[metric] / df[denominator_metric].replace(0, np.nan)
        else:
            df["value"] = df[metric]

        # Group by dimension
        grouped = df.groupby(dimensions)["value"].sum().sort_values(ascending=False)

        return grouped.head(top_n).index.tolist()

    except Exception as e:
        logger.error(f"fetch_top_categories failed: {e}")
        return []
