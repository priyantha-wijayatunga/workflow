from typing import List
import pandas as pd
import os
import requests
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

GRAPHQL_URL = os.getenv("EXTELLIO_GRAPHQL_URL")
APIKEY = os.getenv("EXTELLIO_API_KEY")

GRAPHQL_QUERY = """
    query AnalyticsData(
      $idsite: Int!
      $metrics: [JSON!]!
      $dimensions: [JSON!]!
      $startDate: DateTime!
      $endDate: DateTime!
      $timeGranularity: Period
      $limit: Int
      $filters: JSON
    ) {
      results(
        input: {
          metrics: $metrics
          dimensions: $dimensions
          baseQuery: {
            combinator: "and"
            rules: [{ field: "visitSiteId", value: [$idsite], operator: "=" }]
          }
          mainSegment: {
            id: "all"
            dateQuery: {
              combinator: "and"
              rules: [{ field: "date", value: [$startDate, $endDate], operator: "between" }]
            }
            query: $filters
          }
          timeGranularity: $timeGranularity
          rowLimit: $limit
        }
      ) {
        segmentId
        data
      }
    }
    """
def get_base_query() -> dict:
    return {
        "BASE_QUERY": GRAPHQL_QUERY,
        "GRAPHQL_URL": GRAPHQL_URL,
        "APIKEY": APIKEY
    }

def fetch_extellio_data(
    idsite: int,
    start_date: str,
    end_date: str,
    metrics: List[str],
    dimensions: List[str] = [],
    timeGranularity: str = "DAY",  
    limit: int = 10,
) -> pd.DataFrame:
    variables = {
        "idsite": idsite,
        "metrics": metrics,
        "dimensions": dimensions,
        "startDate": start_date,
        "endDate": end_date,
        "timeGranularity": timeGranularity,
        "limit": limit
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {APIKEY}",
    }

    try:
        response = requests.post(
            GRAPHQL_URL,
            json={"query": GRAPHQL_QUERY, "variables": variables},
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        json_data = response.json()

        if "errors" in json_data:
            raise Exception(f"GraphQL errors: {json_data['errors']}")

        results = json_data.get("data", {}).get("results", [])
        
        if not results or not results[0]["data"]:
            raise Exception("No data found")
          
        df = pd.DataFrame(results[0]["data"])
        return df       

    except Exception as e:
        logger.error(f"Request failed: {e}")
        return pd.DataFrame()