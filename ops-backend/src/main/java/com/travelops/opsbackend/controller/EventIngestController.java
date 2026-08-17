package com.travelops.opsbackend.controller;

import com.travelops.opsbackend.model.FlightEventDTO;
import com.travelops.opsbackend.model.Incident;
import com.travelops.opsbackend.service.IncidentService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;
import java.util.Optional;

@RestController
@RequestMapping("/api/events")
public class EventIngestController {

    private final IncidentService incidentService;

    public EventIngestController(IncidentService incidentService) {
        this.incidentService = incidentService;
    }

    /** ingestion-service posts every FlightEvent here (set OPS_BACKEND_URL there to enable). */
    @PostMapping
    public ResponseEntity<?> receiveEvent(@RequestBody FlightEventDTO event) {
        Optional<Incident> incident = incidentService.handleFlightEvent(event);
        return incident
                .<ResponseEntity<?>>map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.ok(Map.of("message", "Below incident threshold — no incident created")));
    }
}
