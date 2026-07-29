package com.personalai.platform.model.dto;

public record ErrorResponse(
    String error,
    String message,
    int status,
    long timestamp
) {}
