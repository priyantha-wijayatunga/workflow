from fastapi import FastAPI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Decompose Timeseries
from api.routers import decompose_timeseries_endpoint

# Point Analysis
from api.routers import detect_point_anomalies_endpoint
from api.routers import get_normal_neighbors_endpoint
from api.routers import detect_changepoints_endpoint
from api.routers import point_anomaly_root_cause_analysis_endpoint

# Trend Analysis
from api.routers import trend_correlation_analysis_endpoint

app = FastAPI(
    title="Alytiqa Workflow API",
    description="API to support Alytiqa Workflows",
    version="1.0.0"
)

app.include_router(decompose_timeseries_endpoint.router)
app.include_router(detect_point_anomalies_endpoint.router)
app.include_router(get_normal_neighbors_endpoint.router)
app.include_router(point_anomaly_root_cause_analysis_endpoint.router)
app.include_router(trend_correlation_analysis_endpoint.router)
app.include_router(detect_changepoints_endpoint.router)

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "message": "Alytiqa Workflow API is running"}

    
