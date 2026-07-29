package com.personalai.platform.model.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "workflow_history")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class WorkflowHistory {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "workflow_name")
    private String workflowName;

    @Column(name = "session_id")
    private String sessionId;

    private String trigger; // MANUAL, SCHEDULED, WEBHOOK, EVENT

    private String status; // PENDING, RUNNING, COMPLETED, FAILED, CANCELLED

    @Column(columnDefinition = "TEXT")
    private String steps; // JSON array

    @Column(columnDefinition = "TEXT")
    private String inputs; // JSON

    @Column(columnDefinition = "TEXT")
    private String outputs; // JSON

    @Column(name = "duration_ms")
    private Long durationMs;

    @Column(columnDefinition = "TEXT", name = "error_message")
    private String errorMessage;

    @Column(columnDefinition = "TEXT")
    private String metadata;

    @Column(name = "started_at")
    private LocalDateTime startedAt;

    @Column(name = "completed_at")
    private LocalDateTime completedAt;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;
}
