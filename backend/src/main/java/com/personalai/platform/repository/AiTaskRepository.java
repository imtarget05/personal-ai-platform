package com.personalai.platform.repository;

import com.personalai.platform.model.entity.AiTask;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.UUID;

@Repository
public interface AiTaskRepository extends JpaRepository<AiTask, UUID> {
    List<AiTask> findBySessionId(String sessionId);
    List<AiTask> findByStatus(String status);
    List<AiTask> findByTaskType(String taskType);
    Page<AiTask> findBySessionIdOrderByCreatedAtDesc(String sessionId, Pageable pageable);
}