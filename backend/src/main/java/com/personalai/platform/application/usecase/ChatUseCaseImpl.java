package com.personalai.platform.application.usecase;

import com.personalai.platform.domain.port.in.ChatUseCase;
import com.personalai.platform.ai.AIProvider;
import com.personalai.platform.ai.AIProviderFactory;
import com.personalai.platform.model.dto.ChatRequest;
import com.personalai.platform.model.dto.ChatResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

import java.util.List;

@Slf4j
@Service
@RequiredArgsConstructor
public class ChatUseCaseImpl implements ChatUseCase {
    private final AIProviderFactory providerFactory;

    @Override
    public ChatResponse chat(ChatRequest request) {
        AIProvider provider = providerFactory.getProvider(request.provider());
        log.info("[UseCase] Chat via {} (model: {})", provider.getProviderName(),
            request.model() != null ? request.model() : provider.getDefaultModel());
        return provider.chat(request);
    }

    @Override
    public Flux<String> chatStream(ChatRequest request) {
        AIProvider provider = providerFactory.getProvider(request.provider());
        log.info("[UseCase] Chat stream via {}", provider.getProviderName());
        return provider.chatStream(request);
    }

    public List<String> getAvailableProviders() {
        return providerFactory.getAvailableProviders();
    }
}