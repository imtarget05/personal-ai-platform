package com.personalai.platform.domain.model;

import lombok.*;
import java.time.LocalDateTime;
import java.util.UUID;

@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class VideoJob {
    private UUID id;
    private String sessionId;
    private String topic;
    private Integer duration;
    private String style;
    private String language;
    private String voice;
    private String script;
    private String status;
    private Integer progress;
    private String outputUrl;
    private String errorMessage;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    public void updateProgress(int progress) {
        this.progress = progress;
        this.updatedAt = LocalDateTime.now();
    }

    public void markCompleted(String url) {
        this.outputUrl = url;
        this.status = "COMPLETED";
        this.progress = 100;
        this.updatedAt = LocalDateTime.now();
    }

    public void markFailed(String error) {
        this.errorMessage = error;
        this.status = "FAILED";
        this.updatedAt = LocalDateTime.now();
    }
}