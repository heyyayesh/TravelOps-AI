package com.travelops.opsbackend.repository;

import com.travelops.opsbackend.model.Incident;
import org.springframework.data.mongodb.repository.MongoRepository;

import java.util.List;

public interface IncidentRepository extends MongoRepository<Incident, String> {
    List<Incident> findAllByOrderByRiskScoreDesc();
    List<Incident> findByStatus(String status);
}
