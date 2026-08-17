package com.travelops.opsbackend.model;

import java.util.List;

/** Mirrors ai-core's PipelineResponse (app/schemas.py). */
public class PipelineResponseDTO {

    public String flightId;
    public double riskScore;
    public String severity;
    public boolean autoResolved;
    public List<AgentStepDTO> trace;

    public static class AgentStepDTO {
        public String agent;
        public String output;
        public double confidence;
        public String timestamp;
    }
}
