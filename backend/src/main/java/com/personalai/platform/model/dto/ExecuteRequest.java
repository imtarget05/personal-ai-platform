package com.personalai.platform.model.dto;

import jakarta.validation.constraints.NotBlank;
import java.util.Map;

public record ExecuteRequest(
    @NotBlank String task,
    String language,
    String directory,
    Map<String, Object> parameters
) {}
