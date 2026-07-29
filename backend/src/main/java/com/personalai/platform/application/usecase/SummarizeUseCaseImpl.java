package com.personalai.platform.application.usecase;

import com.personalai.platform.domain.port.in.SummarizeUseCase;
import com.personalai.platform.ai.AIProvider;
import com.personalai.platform.ai.AIProviderFactory;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class SummarizeUseCaseImpl implements SummarizeUseCase {
    private final AIProviderFactory providerFactory;

    @Override
    public String summarize(String content) {
        log.info("[UseCase] Summarize: contentLength={}", content.length());
        AIProvider provider = providerFactory.getDefaultProvider();
        return provider.summarize(content);
    }
}