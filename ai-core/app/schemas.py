from typing import Optional, Dict, List
from pydantic import BaseModel


class Route(BaseModel):
    origin: str
    destination: str


class WeatherContext(BaseModel):
    condition: str
    severity: int


class FlightEvent(BaseModel):
    eventId: str
    flightId: str
    carrier: str
    route: Route
    status: str  # ON_TIME | DELAYED | CANCELLED | DIVERTED
    delayMinutes: int
    cause: Optional[str] = None
    passengerCount: int
    fareClassBreakdown: Dict[str, int]
    connectingPassengers: int
    weatherContext: Optional[WeatherContext] = None
    timestamp: str


class RiskScoreResponse(BaseModel):
    flightId: str
    riskScore: float          # 0–1
    severity: str             # LOW | MEDIUM | HIGH | CRITICAL
    estRevenueAtRisk: float
    modelVersion: str
    explanation: List[str]    # human-readable reasons behind the score


class AgentStep(BaseModel):
    agent: str
    output: str
    confidence: float
    timestamp: str


class PipelineResponse(BaseModel):
    flightId: str
    riskScore: float
    severity: str
    autoResolved: bool
    trace: List[AgentStep]
