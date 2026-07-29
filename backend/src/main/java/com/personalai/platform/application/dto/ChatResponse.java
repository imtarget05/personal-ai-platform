package com.personalai.platform.application.dto;

public record ChatResponse(
    String requestId,
    String sessionId,
    String response,
    String provider,
    String model,
    long latencyMs,
    long totalTokens
) {}
