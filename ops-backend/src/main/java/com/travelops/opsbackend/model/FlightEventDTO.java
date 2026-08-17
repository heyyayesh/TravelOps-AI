package com.travelops.opsbackend.model;

import java.util.Map;

/**
 * Mirrors shared/SCHEMA.md#FlightEvent. Kept as a plain DTO (not persisted directly —
 * IncidentService turns qualifying events into an Incident).
 */
public class FlightEventDTO {

    public String eventId;
    public String flightId;
    public String carrier;
    public Route route;
    public String status;          // ON_TIME | DELAYED | CANCELLED | DIVERTED
    public int delayMinutes;
    public String cause;
    public int passengerCount;
    public Map<String, Integer> fareClassBreakdown;
    public int connectingPassengers;
    public WeatherContext weatherContext;
    public String timestamp;

    public static class Route {
        public String origin;
        public String destination;
    }

    public static class WeatherContext {
        public String condition;
        public int severity;
    }
}
