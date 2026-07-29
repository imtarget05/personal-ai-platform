package com.personalai.platform.application.dto;

public record ExecuteResponse(
    String requestId,
    boolean success,
    String output,
    String error,
    long executionTimeMs,
    String status
) {}
