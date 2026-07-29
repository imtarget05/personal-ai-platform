package com.personalai.platform.domain.model;

import com.personalai.platform.domain.model.enums.TaskStatus;
import com.personalai.platform.domain.model.enums.TaskType;
import lombok.*;

import java.time.Duration;
import java.time.LocalDateTime;
import java.util.UUID;

/**
 * Pure domain model — NO JPA annotations.
 * Contains business logic only.
 */
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class AiTask {
    private UUID id;
    private String sessionId;
    private TaskType taskType;
    private String provider;
    private String model;
    private String prompt;
    private String response;
    private TaskStatus status;
    private String metadata;
    private Long totalTokens;
    private Long latencyMs;
    private Double cost;
    private String errorMessage;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    public void markCompleted(String response, long latencyMs, long totalTokens) {
        this.response = response;
        this.latencyMs = latencyMs;
        this.totalTokens = totalTokens;
        this.status = TaskStatus.COMPLETED;
        this.updatedAt = LocalDateTime.now();
    }

    public void markFailed(String error) {
        this.errorMessage = error;
        this.status = TaskStatus.FAILED;
        this.updatedAt = LocalDateTime.now();
    }

    public boolean canRetry() {
        return status == TaskStatus.FAILED && errorMessage != null;
    }

    public Duration getDuration() {
        if (createdAt != null && updatedAt != null) {
            return Duration.between(createdAt, updatedAt);
        }
        return Duration.ZERO;
    }
}