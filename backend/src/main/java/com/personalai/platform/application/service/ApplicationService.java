package com.personalai.platform.application.service;

import com.personalai.platform.model.dto.*;
import com.personalai.platform.application.usecase.ChatUseCaseImpl;
import com.personalai.platform.application.usecase.CreateVideoUseCaseImpl;
import com.personalai.platform.application.usecase.ExecuteCodeUseCaseImpl;
import com.personalai.platform.application.usecase.SearchKnowledgeUseCaseImpl;
import com.personalai.platform.application.usecase.SummarizeUseCaseImpl;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

import java.util.List;
import java.util.Map;

@Slf4j
@Service
@RequiredArgsConstructor
public class ApplicationService {

    private final ChatUseCaseImpl chatUseCase;
    private final ExecuteCodeUseCaseImpl executeCodeUseCase;
    private final CreateVideoUseCaseImpl createVideoUseCase;
    private final SearchKnowledgeUseCaseImpl searchKnowledgeUseCase;
    private final SummarizeUseCaseImpl summarizeUseCase;

    public ChatResponse chat(ChatRequest request) { return chatUseCase.chat(request); }
    public Flux<String> chatStream(ChatRequest request) { return chatUseCase.chatStream(request); }
    public ExecuteResponse executeCode(ExecuteRequest request) { return executeCodeUseCase.execute(request); }
    public VideoCreateResponse createVideo(VideoCreateRequest request) { return createVideoUseCase.createVideo(request); }
    public VideoCreateResponse getVideoJobStatus(String jobId) { return createVideoUseCase.getJobStatus(jobId); }
    public List<Map<String, Object>> search(String query, int topK) { return searchKnowledgeUseCase.search(query, topK); }
    public String summarize(String content) { return summarizeUseCase.summarize(content); }
    public List<String> getAvailableProviders() { return chatUseCase.getAvailableProviders(); }

    public Map<String, Object> getSystemStatus() {
        return Map.of("gateway", "running", "providers", getAvailableProviders(), "architecture", "clean-architecture");
    }
}