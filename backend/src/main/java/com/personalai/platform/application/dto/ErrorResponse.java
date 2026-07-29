package com.personalai.platform.application.dto;

public record ErrorResponse(
    String error,
    String message,
    int status,
    long timestamp
) {}
