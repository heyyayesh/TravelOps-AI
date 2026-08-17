from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .schemas import FlightEvent, RiskScoreResponse, PipelineResponse
from .risk_model import MODEL_VERSION
from .agents import Pipeline, PrioritizationAgent
from . import route_risk_model
from . import llm_client

app = FastAPI(title="TravelOps AI — ai-core", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten before anything resembling production
    allow_methods=["*"],
    allow_headers=["*"],
)

pipeline = Pipeline()
prioritization = PrioritizationAgent()


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "ai-core",
        "heuristicVersion": MODEL_VERSION,
        "routeRiskModelLoaded": route_risk_model.is_available(),
        "llmProvider": llm_client.PROVIDER,
        "llmConfigured": llm_client.is_configured(),
    }


@app.get("/model/metrics")
def model_metrics():
    """Real evaluation metrics for the trained route-risk model — accuracy, per-class
    precision/recall/F1, confusion matrix, top feature importances. Backs the
    'Model Performance' panel."""
    return route_risk_model.get_metrics()


@app.post("/score", response_model=RiskScoreResponse)
def score(event: FlightEvent):
    """Blended risk score (heuristic severity + trained route-risk propensity) — used by
    ops-backend and the frontend for quick triage/ranking."""
    step, final_score, severity, revenue = prioritization.run(event)
    return RiskScoreResponse(
        flightId=event.flightId,
        riskScore=final_score,
        severity=severity,
        estRevenueAtRisk=revenue,
        modelVersion=f"{MODEL_VERSION}+route-risk" if route_risk_model.is_available() else MODEL_VERSION,
        explanation=step.output.split(" | "),
    )


@app.post("/pipeline/run", response_model=PipelineResponse)
def run_pipeline(event: FlightEvent):
    """Full agent pipeline — detection through communication, with a reasoning trace.
    This is what ops-backend calls to build an Incident record."""
    return pipeline.run(event)
