package com.personalai.platform.model.dto;

public record VideoCreateResponse(
    String jobId,
    String status,
    String outputUrl,
    int progress
) {}
