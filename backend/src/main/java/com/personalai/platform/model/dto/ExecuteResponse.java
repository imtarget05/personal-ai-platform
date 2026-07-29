package com.personalai.platform.model.dto;

public record ExecuteResponse(
    String requestId,
    boolean success,
    String output,
    String error,
    long executionTimeMs,
    String status
) {}
