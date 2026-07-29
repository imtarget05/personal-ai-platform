package com.personalai.platform.model.dto;

import jakarta.validation.constraints.NotBlank;
import java.util.Map;

public record ChatRequest(
    @NotBlank String message,
    String sessionId,
    String provider,
    String model,
    Map<String, Object> context
) {}
