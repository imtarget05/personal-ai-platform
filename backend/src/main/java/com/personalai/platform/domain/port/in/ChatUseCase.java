package com.personalai.platform.domain.port.in;

import com.personalai.platform.model.dto.ChatRequest;
import com.personalai.platform.model.dto.ChatResponse;
import reactor.core.publisher.Flux;

public interface ChatUseCase {
    ChatResponse chat(ChatRequest request);
    Flux<String> chatStream(ChatRequest request);
}