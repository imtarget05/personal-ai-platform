package com.personalai.platform.domain.port.in;

import com.personalai.platform.model.dto.ExecuteRequest;
import com.personalai.platform.model.dto.ExecuteResponse;

public interface ExecuteCodeUseCase {
    ExecuteResponse execute(ExecuteRequest request);
}