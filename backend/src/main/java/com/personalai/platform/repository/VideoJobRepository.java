package com.personalai.platform.repository;

import com.personalai.platform.model.entity.VideoJob;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface VideoJobRepository extends JpaRepository<VideoJob, UUID> {
    Optional<VideoJob> findById(UUID id);
    List<VideoJob> findByStatus(String status);
    List<VideoJob> findBySessionId(String sessionId);
}