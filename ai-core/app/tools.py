"""
Real tool functions for the Resolution and Vendor agents to call. These hit
ingestion-service's live mock data — the same flights.json/vendors.json the dashboard
and event generator use — so the LLM's recommendations are grounded in actual lookups
rather than invented flight numbers or hotel names.
"""
import os
import httpx

INGESTION_URL = os.environ.get("INGESTION_SERVICE_URL", "http://localhost:4001/api")

TOOL_SCHEMAS = {
    "search_alternate_itineraries": {
        "type": "function",
        "function": {
            "name": "search_alternate_itineraries",
            "description": (
                "Search the flight schedule for alternate flights on the same route as a "
                "disrupted flight, excluding the disrupted flight itself. Returns up to "
                "`limit` candidates with flight ID, carrier, scheduled departure time, and "
                "duration."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "origin": {"type": "string", "description": "3-letter origin airport code"},
                    "destination": {"type": "string", "description": "3-letter destination airport code"},
                    "exclude_flight_id": {"type": "string", "description": "Flight ID to exclude (the disrupted one)"},
                    "limit": {"type": "integer", "description": "Max results", "default": 3},
                },
                "required": ["origin", "destination"],
            },
        },
    },
    "match_vendors": {
        "type": "function",
        "function": {
            "name": "match_vendors",
            "description": (
                "Search the vendor directory for backup hotels or ground transport near a "
                "given city, sorted by rating. Use vendor_type='HOTEL' for stranded-passenger "
                "lodging or 'GROUND_TRANSPORT' for alternate transport."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "3-letter airport/city code"},
                    "vendor_type": {"type": "string", "enum": ["HOTEL", "GROUND_TRANSPORT"]},
                    "limit": {"type": "integer", "description": "Max results", "default": 2},
                },
                "required": ["city", "vendor_type"],
            },
        },
    },
}


def search_alternate_itineraries(origin: str, destination: str, exclude_flight_id: str = None, limit: int = 3):
    try:
        resp = httpx.get(f"{INGESTION_URL}/flights", timeout=5.0)
        resp.raise_for_status()
        flights = resp.json()
    except Exception as e:  # noqa: BLE001
        return {"error": f"Could not reach ingestion-service: {e}"}

    matches = [
        f for f in flights
        if f["route"]["origin"] == origin
        and f["route"]["destination"] == destination
        and f["flightId"] != exclude_flight_id
    ]
    matches.sort(key=lambda f: f["scheduledDepartureLocal"])
    return matches[:limit] if matches else {"message": "No alternate flights found on this route in the mock schedule."}


def match_vendors(city: str, vendor_type: str, limit: int = 2):
    try:
        resp = httpx.get(f"{INGESTION_URL}/vendors", timeout=5.0)
        resp.raise_for_status()
        vendors = resp.json()
    except Exception as e:  # noqa: BLE001
        return {"error": f"Could not reach ingestion-service: {e}"}

    matches = [v for v in vendors if v["city"] == city and v["type"] == vendor_type]
    matches.sort(key=lambda v: -v["rating"])
    return matches[:limit] if matches else {"message": f"No {vendor_type} vendors found for {city} in the mock directory."}


DISPATCH = {
    "search_alternate_itineraries": search_alternate_itineraries,
    "match_vendors": match_vendors,
}


def call_tool(name: str, arguments: dict) -> dict:
    """Provider-agnostic dispatch used by both LLMClient implementations — looks up the
    real function by name and calls it with the model-provided arguments."""
    fn = DISPATCH.get(name)
    if not fn:
        return {"error": f"Unknown tool {name}"}
    try:
        return fn(**arguments)
    except TypeError as e:
        return {"error": f"Bad arguments for {name}: {e}"}
