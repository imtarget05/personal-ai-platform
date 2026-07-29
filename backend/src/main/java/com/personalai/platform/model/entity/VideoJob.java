package com.personalai.platform.model.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "video_jobs")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class VideoJob {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "session_id")
    private String sessionId;

    private String topic;

    private Integer duration;

    private String style;

    private String language;

    private String voice;

    @Column(columnDefinition = "TEXT")
    private String script;

    private String status; // PENDING, RESEARCHING, WRITING_SCRIPT, GENERATING_IMAGES, GENERATING_VOICE, GENERATING_SUBTITLES, RENDERING, COMPLETED, FAILED

    private Integer progress;

    @Column(name = "output_url")
    private String outputUrl;

    @Column(columnDefinition = "TEXT")
    private String metadata;

    @Column(columnDefinition = "TEXT", name = "error_message")
    private String errorMessage;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at")
    private LocalDateTime updatedAt;
}
