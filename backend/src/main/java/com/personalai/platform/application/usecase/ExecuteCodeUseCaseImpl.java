package com.personalai.platform.application.usecase;

import com.personalai.platform.domain.port.in.ExecuteCodeUseCase;
import com.personalai.platform.domain.port.out.CodeExecutor;
import com.personalai.platform.model.dto.ExecuteRequest;
import com.personalai.platform.model.dto.ExecuteResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class ExecuteCodeUseCaseImpl implements ExecuteCodeUseCase {
    private final CodeExecutor codeExecutor;

    @Override
    public ExecuteResponse execute(ExecuteRequest request) {
        log.info("[UseCase] Execute code: task={}, language={}", request.task(), request.language());
        return codeExecutor.execute(request);
    }
}