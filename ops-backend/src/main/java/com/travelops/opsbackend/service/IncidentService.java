package com.travelops.opsbackend.service;

import com.travelops.opsbackend.model.FlightEventDTO;
import com.travelops.opsbackend.model.Incident;
import com.travelops.opsbackend.model.PipelineResponseDTO;
import com.travelops.opsbackend.repository.IncidentRepository;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

@Service
public class IncidentService {

    // events scoring below this never become a persisted Incident — keeps the
    // ambient ON_TIME trickle from ingestion-service out of the dashboard noise
    private static final double INCIDENT_THRESHOLD = 0.15;

    private final AiCoreClient aiCoreClient;
    private final IncidentRepository incidentRepository;

    public IncidentService(AiCoreClient aiCoreClient, IncidentRepository incidentRepository) {
        this.aiCoreClient = aiCoreClient;
        this.incidentRepository = incidentRepository;
    }

    /**
     * Entry point called whenever ingestion-service posts a FlightEvent.
     * Returns empty if the event didn't cross the incident threshold (e.g. ON_TIME).
     */
    public Optional<Incident> handleFlightEvent(FlightEventDTO event) {
        PipelineResponseDTO pipelineResult = aiCoreClient.runPipeline(event);

        if (pipelineResult.riskScore < INCIDENT_THRESHOLD) {
            return Optional.empty();
        }

        Incident incident = new Incident();
        incident.setFlightId(event.flightId);
        incident.setCarrier(event.carrier);
        incident.setRiskScore(pipelineResult.riskScore);
        incident.setSeverity(pipelineResult.severity);
        incident.setImpactedPassengers(event.passengerCount);
        incident.setAutoResolved(pipelineResult.autoResolved);
        incident.setStatus(pipelineResult.autoResolved ? "RESOLVED" : "OPEN");

        List<Incident.AgentStep> trace = new ArrayList<>();
        for (PipelineResponseDTO.AgentStepDTO step : pipelineResult.trace) {
            trace.add(new Incident.AgentStep(step.agent, step.output, step.confidence, step.timestamp));
        }
        incident.setAgentTrace(trace);

        return Optional.of(incidentRepository.save(incident));
    }

    public List<Incident> listAllByRisk() {
        return incidentRepository.findAllByOrderByRiskScoreDesc();
    }

    public Optional<Incident> findById(String id) {
        return incidentRepository.findById(id);
    }

    public Optional<Incident> updateStatus(String id, String newStatus) {
        return incidentRepository.findById(id).map(incident -> {
            incident.setStatus(newStatus);
            return incidentRepository.save(incident);
        });
    }
}
