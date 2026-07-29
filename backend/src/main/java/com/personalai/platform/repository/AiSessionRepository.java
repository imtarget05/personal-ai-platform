package com.personalai.platform.repository;

import com.personalai.platform.model.entity.AiSession;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface AiSessionRepository extends JpaRepository<AiSession, UUID> {
    Optional<AiSession> findBySessionId(String sessionId);
    List<AiSession> findByIsActiveTrue();
    void deleteByExpiredAtBefore(LocalDateTime dateTime);
}