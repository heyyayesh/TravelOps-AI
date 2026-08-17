"""
Agent pipeline.

DetectionAgent + PrioritizationAgent are deterministic/ML-backed (risk_model.py +
route_risk_model.py — see those files).

ResolutionAgent, VendorAgent, and CommunicationAgent use an open-weight model behind
llm_client.py's switchable interface — LLM_PROVIDER=ollama (local) or =groq (cloud free
tier), same agent code either way. ResolutionAgent and VendorAgent use real tool-calling
against live ingestion-service data (tools.py); CommunicationAgent is a plain generation
call chained with ResolutionAgent's output as context. All three fall back to a
clearly-labeled stub if no provider is reachable, so the rest of the pipeline still
works without one.

Keep every agent's `run()` signature and AgentStep-shaped return the same as you
upgrade internals — that's what keeps ops-backend's orchestration call unchanged.
"""
from datetime import datetime, timezone
from typing import List

from .schemas import FlightEvent, AgentStep, PipelineResponse
from .risk_model import score_event
from . import route_risk_model
from . import llm_client
from . import tools as tool_schemas

AUTO_RESOLVE_THRESHOLD = 0.55  # below this severity, the pipeline marks the incident auto-resolvable
HEURISTIC_WEIGHT = 0.7   # observed-event severity (this specific disruption)
ROUTE_RISK_WEIGHT = 0.3  # historical route/season propensity (trained model), when available


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DetectionAgent:
    name = "DetectionAgent"

    def run(self, event: FlightEvent) -> AgentStep:
        is_disruption = event.status != "ON_TIME"
        output = (
            f"Disruption detected: {event.status} ({event.cause or 'n/a'}), "
            f"{event.delayMinutes}min delay affecting {event.passengerCount} passengers."
            if is_disruption
            else "No disruption — flight on time."
        )
        return AgentStep(agent=self.name, output=output, confidence=0.95 if is_disruption else 0.99, timestamp=_now())


class PrioritizationAgent:
    name = "PrioritizationAgent"

    def run(self, event: FlightEvent):
        heuristic_score, heuristic_severity, revenue, reasons = score_event(event)

        final_score = heuristic_score
        severity = heuristic_severity

        # blend in the trained route-risk model's historical propensity, when it's loaded
        try:
            month = int(event.timestamp[5:7])
        except (ValueError, IndexError):
            month = 6
        route_pred = route_risk_model.predict_route_risk(
            carrier_code=event.carrier[:2].upper(),
            airport_code=event.route.origin,
            month=month,
            scheduled_flights=max(20, event.passengerCount // 6),
        )
        if route_pred:
            propensity, route_bucket, note = route_pred
            final_score = round(HEURISTIC_WEIGHT * heuristic_score + ROUTE_RISK_WEIGHT * propensity, 3)
            severity = _severity_from_score(final_score)
            reasons.append(note)
            reasons.append(
                f"Blended score: {HEURISTIC_WEIGHT:.0%} observed-event severity ({heuristic_score:.2f}) "
                f"+ {ROUTE_RISK_WEIGHT:.0%} historical route propensity ({propensity:.2f}) = {final_score:.2f}"
            )
        else:
            reasons.append("Route-risk model not loaded — using observed-event heuristic only.")

        step = AgentStep(
            agent=self.name,
            output=f"Risk score {final_score} → {severity}. Est. revenue at risk: ₹{revenue:,.0f}. " + " | ".join(reasons),
            confidence=0.9 if route_pred else 0.75,
            timestamp=_now(),
        )
        return step, final_score, severity, revenue


def _severity_from_score(score: float) -> str:
    if score >= 0.75:
        return "CRITICAL"
    if score >= 0.55:
        return "HIGH"
    if score >= 0.30:
        return "MEDIUM"
    return "LOW"


class ResolutionAgent:
    """
    Real LLM tool-calling against an open-weight model — local (Ollama) or cloud free
    tier (Groq), switchable via LLM_PROVIDER. Falls back to a stub if no provider is
    reachable, so the service still runs without one.
    """

    name = "ResolutionAgent"
    SYSTEM_PROMPT = (
        "You are an airline operations resolution assistant. Given a disrupted flight, "
        "call search_alternate_itineraries to find real alternate flights on the same "
        "route, then recommend the best one and briefly justify the trade-off (soonest "
        "departure vs. duration vs. connections). If no alternates exist, say so plainly. "
        "Respond in 2-3 sentences, plain text, no markdown."
    )

    def run(self, event: FlightEvent, severity: str) -> AgentStep:
        if event.status == "ON_TIME":
            return AgentStep(agent=self.name, output="No action needed.", confidence=0.99, timestamp=_now())

        client = llm_client.get_client()
        if not client:
            output = (
                f"[STUB — no LLM provider reachable ({_provider_hint()})] Would search "
                f"alternate itineraries for {event.flightId} ({event.route.origin}->{event.route.destination})."
            )
            return AgentStep(agent=self.name, output=output, confidence=0.4, timestamp=_now())

        user_msg = (
            f"Flight {event.flightId} ({event.carrier}) from {event.route.origin} to "
            f"{event.route.destination} is {event.status} ({event.cause}, "
            f"{event.delayMinutes} min delay), affecting {event.passengerCount} passengers "
            f"({event.connectingPassengers} with connections). Find and recommend an alternate."
        )
        try:
            output = client.chat_with_tools(
                system=self.SYSTEM_PROMPT,
                user_msg=user_msg,
                tools=[tool_schemas.TOOL_SCHEMAS["search_alternate_itineraries"]],
                dispatch=tool_schemas.call_tool,
            )
            return AgentStep(agent=self.name, output=output, confidence=0.85, timestamp=_now())
        except Exception as e:  # noqa: BLE001
            return AgentStep(
                agent=self.name,
                output=f"[LLM call failed via {client.provider}: {e}] Falling back — no alternate itinerary generated this cycle.",
                confidence=0.2,
                timestamp=_now(),
            )


class VendorAgent:
    """Real LLM tool-calling (Ollama or Groq, switchable) for backup hotel/transport coordination."""

    name = "VendorAgent"
    SYSTEM_PROMPT = (
        "You are a vendor coordination assistant for stranded airline passengers. Call "
        "match_vendors to find backup hotel or ground-transport options near the "
        "affected city, then draft a short coordination note recommending the best "
        "option and why. If none are found, say so plainly. Respond in 2-3 sentences, "
        "plain text, no markdown."
    )

    def run(self, event: FlightEvent, severity: str) -> AgentStep:
        needs_vendor = severity in ("HIGH", "CRITICAL") and event.status in ("CANCELLED", "DELAYED")
        if not needs_vendor:
            return AgentStep(agent=self.name, output="No vendor coordination required.", confidence=0.9, timestamp=_now())

        client = llm_client.get_client()
        if not client:
            output = (
                f"[STUB — no LLM provider reachable ({_provider_hint()})] Would match backup "
                f"hotel/transport near {event.route.destination}."
            )
            return AgentStep(agent=self.name, output=output, confidence=0.4, timestamp=_now())

        vendor_type = "HOTEL" if event.delayMinutes >= 180 or event.status == "CANCELLED" else "GROUND_TRANSPORT"
        user_msg = (
            f"Flight {event.flightId} is {event.status} ({event.cause}), stranding passengers "
            f"near {event.route.destination}. {event.passengerCount} passengers affected. "
            f"Find {vendor_type.lower().replace('_', ' ')} options near {event.route.destination}."
        )
        try:
            output = client.chat_with_tools(
                system=self.SYSTEM_PROMPT,
                user_msg=user_msg,
                tools=[tool_schemas.TOOL_SCHEMAS["match_vendors"]],
                dispatch=tool_schemas.call_tool,
            )
            return AgentStep(agent=self.name, output=output, confidence=0.85, timestamp=_now())
        except Exception as e:  # noqa: BLE001
            return AgentStep(
                agent=self.name,
                output=f"[LLM call failed via {client.provider}: {e}] Falling back — no vendor coordination drafted this cycle.",
                confidence=0.2,
                timestamp=_now(),
            )


class CommunicationAgent:
    """Real LLM-generated passenger notification (Ollama or Groq, switchable, no tool
    needed — pure generation grounded in the disruption + whatever ResolutionAgent
    already found)."""

    name = "CommunicationAgent"
    SYSTEM_PROMPT = (
        "You are an airline passenger communication assistant. Write a concise, "
        "empathetic, factual notification for passengers affected by a flight "
        "disruption. Reference the alternate plan if one is provided. Under 80 words, "
        "plain text, no markdown, no subject line."
    )

    def run(self, event: FlightEvent, severity: str, resolution_context: str = "") -> AgentStep:
        if event.status == "ON_TIME":
            return AgentStep(agent=self.name, output="No notification needed.", confidence=0.99, timestamp=_now())

        client = llm_client.get_client()
        if not client:
            output = (
                f"[STUB — no LLM provider reachable ({_provider_hint()})] Would draft passenger "
                f"notification for {event.status.lower()} flight {event.flightId}, severity={severity}."
            )
            return AgentStep(agent=self.name, output=output, confidence=0.4, timestamp=_now())

        user_msg = (
            f"Flight {event.flightId} ({event.carrier}), {event.route.origin} to "
            f"{event.route.destination}, is {event.status} due to {event.cause}"
            f"{f', {event.delayMinutes} min delay' if event.status == 'DELAYED' else ''}. "
            f"Resolution context: {resolution_context or 'none yet available'}. "
            f"Write the passenger notification."
        )
        try:
            output = client.simple_chat(system=self.SYSTEM_PROMPT, user_msg=user_msg)
            return AgentStep(agent=self.name, output=output or "(empty response)", confidence=0.85, timestamp=_now())
        except Exception as e:  # noqa: BLE001
            return AgentStep(
                agent=self.name,
                output=f"[LLM call failed via {client.provider}: {e}] Falling back — no notification drafted this cycle.",
                confidence=0.2,
                timestamp=_now(),
            )


def _provider_hint() -> str:
    if llm_client.PROVIDER == "groq":
        return "LLM_PROVIDER=groq but GROQ_API_KEY not set or unreachable"
    return f"LLM_PROVIDER=ollama but Ollama not reachable at {llm_client.OLLAMA_HOST}"


class Pipeline:
    """Coordinator — runs every agent in sequence and returns the full trace."""

    def __init__(self):
        self.detection = DetectionAgent()
        self.prioritization = PrioritizationAgent()
        self.resolution = ResolutionAgent()
        self.vendor = VendorAgent()
        self.communication = CommunicationAgent()

    def run(self, event: FlightEvent) -> PipelineResponse:
        trace: List[AgentStep] = []

        trace.append(self.detection.run(event))

        prio_step, score, severity, revenue = self.prioritization.run(event)
        trace.append(prio_step)

        resolution_step = self.resolution.run(event, severity)
        trace.append(resolution_step)
        trace.append(self.vendor.run(event, severity))
        trace.append(self.communication.run(event, severity, resolution_context=resolution_step.output))

        auto_resolved = score < AUTO_RESOLVE_THRESHOLD and event.status != "CANCELLED"

        return PipelineResponse(
            flightId=event.flightId,
            riskScore=score,
            severity=severity,
            autoResolved=auto_resolved,
            trace=trace,
        )
