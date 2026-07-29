package com.personalai.platform.repository;

import com.personalai.platform.model.entity.WorkflowHistory;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.UUID;

@Repository
public interface WorkflowHistoryRepository extends JpaRepository<WorkflowHistory, UUID> {
    List<WorkflowHistory> findBySessionIdOrderByCreatedAtDesc(String sessionId);
    List<WorkflowHistory> findByStatus(String status);
    List<WorkflowHistory> findByWorkflowName(String workflowName);
}