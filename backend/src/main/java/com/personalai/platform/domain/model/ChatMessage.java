package com.personalai.platform.domain.model;

import lombok.*;
import java.time.LocalDateTime;
import java.util.UUID;

@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class ChatMessage {
    private UUID id;
    private String sessionId;
    private String role;
    private String content;
    private String provider;
    private String model;
    private Integer totalTokens;
    private Long latencyMs;
    private LocalDateTime createdAt;
}