package com.travelops.opsbackend.service;

import com.travelops.opsbackend.model.FlightEventDTO;
import com.travelops.opsbackend.model.PipelineResponseDTO;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public class AiCoreClient {

    private final RestTemplate restTemplate;

    @Value("${aicore.base-url}")
    private String aiCoreBaseUrl;

    public AiCoreClient(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    /** Calls ai-core's full agent pipeline for one flight event. */
    public PipelineResponseDTO runPipeline(FlightEventDTO event) {
        String url = aiCoreBaseUrl + "/pipeline/run";
        return restTemplate.postForObject(url, event, PipelineResponseDTO.class);
    }
}
