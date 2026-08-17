export interface FlightEvent {
  eventId: string;
  flightId: string;
  carrier: string;
  route: { origin: string; destination: string };
  status: 'ON_TIME' | 'DELAYED' | 'CANCELLED' | 'DIVERTED';
  delayMinutes: number;
  cause: string | null;
  passengerCount: number;
  fareClassBreakdown: { economy: number; premium: number; business: number };
  connectingPassengers: number;
  weatherContext: { condition: string; severity: number } | null;
  timestamp: string;
}

export interface RiskScoreResponse {
  flightId: string;
  riskScore: number;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  estRevenueAtRisk: number;
  modelVersion: string;
  explanation: string[];
}

/** A FlightEvent merged with its ai-core risk score — what the dashboard table renders. */
export interface IncidentRow extends FlightEvent {
  riskScore: number;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  estRevenueAtRisk: number;
  explanation: string[];
}

/** Mirrors ai-core's GET /health response — used for the LLM provider indicator. */
export interface HealthResponse {
  ok: boolean;
  service: string;
  heuristicVersion: string;
  routeRiskModelLoaded: boolean;
  llmProvider: string;      // "ollama" | "groq"
  llmConfigured: boolean;   // false => LLM agents run in stub/fallback mode
}
