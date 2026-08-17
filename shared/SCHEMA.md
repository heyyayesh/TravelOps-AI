# TravelOps AI — Shared Data Contracts

Every service reads/writes these shapes. Change here first if you need to change a field —
then update ingestion-service, ai-core, and ops-backend together.

## FlightEvent (emitted by ingestion-service)
```json
{
  "eventId": "evt_8f2a1c",
  "flightId": "AI202",
  "carrier": "Air India",
  "route": { "origin": "DEL", "destination": "BOM" },
  "scheduledDeparture": "2026-08-20T14:30:00Z",
  "scheduledArrival": "2026-08-20T16:45:00Z",
  "status": "DELAYED",              // ON_TIME | DELAYED | CANCELLED | DIVERTED
  "delayMinutes": 185,
  "cause": "WEATHER",               // WEATHER | MECHANICAL | CREW | ATC | OVERBOOKING | UNKNOWN
  "passengerCount": 178,
  "fareClassBreakdown": { "economy": 150, "premium": 20, "business": 8 },
  "connectingPassengers": 34,
  "weatherContext": { "condition": "THUNDERSTORM", "severity": 3 },
  "timestamp": "2026-08-20T13:10:00Z"
}
```

## Incident (created by ops-backend from a FlightEvent that crosses the risk threshold)
```json
{
  "incidentId": "inc_4471",
  "flightId": "AI202",
  "status": "OPEN",                 // OPEN | IN_PROGRESS | RESOLVED | ESCALATED
  "riskScore": 0.82,                // 0–1, from ai-core risk model
  "severity": "HIGH",               // LOW | MEDIUM | HIGH | CRITICAL
  "impactedPassengers": 178,
  "estRevenueAtRisk": 41200,
  "agentTrace": [
    { "agent": "DetectionAgent", "output": "...", "confidence": 0.91, "timestamp": "..." },
    { "agent": "PrioritizationAgent", "output": "...", "confidence": 0.88, "timestamp": "..." },
    { "agent": "ResolutionAgent", "output": "...", "confidence": 0.76, "timestamp": "..." },
    { "agent": "VendorAgent", "output": "...", "confidence": 0.80, "timestamp": "..." },
    { "agent": "CommunicationAgent", "output": "...", "confidence": 0.93, "timestamp": "..." }
  ],
  "autoResolved": false,
  "createdAt": "2026-08-20T13:11:02Z",
  "updatedAt": "2026-08-20T13:12:40Z"
}
```

## Vendor (seed data, used by VendorAgent)
```json
{
  "vendorId": "ven_hh_del_01",
  "type": "HOTEL",                  // HOTEL | GROUND_TRANSPORT
  "name": "Hotel Sample DEL",
  "city": "DEL",
  "rating": 4.2,
  "availableRooms": 40,
  "pricePerNight": 5200
}
```

## Passenger / PNR (seed data)
```json
{
  "pnr": "X8J2QP",
  "flightId": "AI202",
  "name": "Sample Passenger",
  "fareClass": "ECONOMY",
  "tier": "SILVER",                 // BASE | SILVER | GOLD | PLATINUM
  "contact": { "email": "...", "phone": "..." }
}
```

## Service responsibilities (Day 1 scope)
| Service | Owns | Talks to |
|---|---|---|
| ingestion-service | Generates/streams `FlightEvent`s | Pushes to ops-backend via REST (Day 1) / Redis pub-sub (later) |
| ai-core | Risk scoring + agent pipeline (stubbed Day 1, real Day 2) | Called by ops-backend |
| ops-backend | Persists `Incident`, orchestrates ai-core calls, serves frontend | Mongo, ai-core, ingestion-service |
| frontend | Dashboard, incident drill-down | ops-backend REST API |
