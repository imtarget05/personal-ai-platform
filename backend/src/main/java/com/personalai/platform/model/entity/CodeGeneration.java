package com.personalai.platform.model.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "code_generation")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class CodeGeneration {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(name = "session_id")
    private String sessionId;

    @Column(columnDefinition = "TEXT")
    private String task;

    private String language;

    @Column(columnDefinition = "TEXT", name = "source_code")
    private String sourceCode;

    @Column(columnDefinition = "TEXT", name = "test_code")
    private String testCode;

    @Column(name = "file_path")
    private String filePath;

    private String status; // PENDING, GENERATING, TESTING, COMPLETED, FAILED

    @Column(columnDefinition = "TEXT", name = "test_results")
    private String testResults;

    @Column(columnDefinition = "TEXT", name = "error_message")
    private String errorMessage;

    @Column(columnDefinition = "TEXT")
    private String metadata;

    @CreationTimestamp
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at")
    private LocalDateTime updatedAt;
}
