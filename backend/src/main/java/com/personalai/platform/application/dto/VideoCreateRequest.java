package com.personalai.platform.application.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

public record VideoCreateRequest(
    @NotBlank String topic,
    @Positive int duration,
    String style,
    String language,
    String voice
) {}
