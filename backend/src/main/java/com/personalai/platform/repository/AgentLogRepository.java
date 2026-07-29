package com.personalai.platform.repository;

import com.personalai.platform.model.entity.AgentLog;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

@Repository
public interface AgentLogRepository extends JpaRepository<AgentLog, UUID> {
    List<AgentLog> findBySessionIdOrderByCreatedAtDesc(String sessionId);
    List<AgentLog> findByAgentNameAndCreatedAtAfter(String agentName, LocalDateTime after);

    @Modifying
    @Query("delete from AgentLog a where a.createdAt < :date")
    void deleteOlderThan(@Param("date") LocalDateTime date);
}