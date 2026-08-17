package com.travelops.opsbackend.model;

import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Document(collection = "incidents")
public class Incident {

    @Id
    private String id;

    private String flightId;
    private String carrier;
    private String status = "OPEN";       // OPEN | IN_PROGRESS | RESOLVED | ESCALATED
    private double riskScore;
    private String severity;              // LOW | MEDIUM | HIGH | CRITICAL
    private int impactedPassengers;
    private double estRevenueAtRisk;
    private boolean autoResolved;
    private List<AgentStep> agentTrace = new ArrayList<>();
    private Instant createdAt = Instant.now();
    private Instant updatedAt = Instant.now();

    public static class AgentStep {
        public String agent;
        public String output;
        public double confidence;
        public String timestamp;

        public AgentStep() {}

        public AgentStep(String agent, String output, double confidence, String timestamp) {
            this.agent = agent;
            this.output = output;
            this.confidence = confidence;
            this.timestamp = timestamp;
        }
    }

    // --- getters / setters ---
    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getFlightId() { return flightId; }
    public void setFlightId(String flightId) { this.flightId = flightId; }

    public String getCarrier() { return carrier; }
    public void setCarrier(String carrier) { this.carrier = carrier; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; this.updatedAt = Instant.now(); }

    public double getRiskScore() { return riskScore; }
    public void setRiskScore(double riskScore) { this.riskScore = riskScore; }

    public String getSeverity() { return severity; }
    public void setSeverity(String severity) { this.severity = severity; }

    public int getImpactedPassengers() { return impactedPassengers; }
    public void setImpactedPassengers(int impactedPassengers) { this.impactedPassengers = impactedPassengers; }

    public double getEstRevenueAtRisk() { return estRevenueAtRisk; }
    public void setEstRevenueAtRisk(double estRevenueAtRisk) { this.estRevenueAtRisk = estRevenueAtRisk; }

    public boolean isAutoResolved() { return autoResolved; }
    public void setAutoResolved(boolean autoResolved) { this.autoResolved = autoResolved; }

    public List<AgentStep> getAgentTrace() { return agentTrace; }
    public void setAgentTrace(List<AgentStep> agentTrace) { this.agentTrace = agentTrace; }

    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
