package com.personalai.platform.application.dto;

public record VideoCreateResponse(
    String jobId,
    String status,
    String outputUrl,
    int progress
) {}
