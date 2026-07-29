package com.personalai.platform.infrastructure.controller;

import com.personalai.platform.model.dto.*;
import com.personalai.platform.application.service.ApplicationService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

import java.util.List;
import java.util.Map;

/**
 * Infrastructure controller — adapter for web requests.
 * Delegates to ApplicationService (use case facade).
 */
@Slf4j
@RestController
@RequiredArgsConstructor
public class AIController {

    private final ApplicationService appService;

    @PostMapping("/api/v1/chat")
    public ChatResponse chat(@Valid @RequestBody ChatRequest request) {
        log.info("POST /api/v1/chat - provider={}", request.provider());
        return appService.chat(request);
    }

    @GetMapping(value = "/api/v1/chat/stream", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<String> chatStream(
            @RequestParam String message,
            @RequestParam(required = false) String sessionId,
            @RequestParam(required = false) String provider) {
        var request = new ChatRequest(message, sessionId, provider, null, null);
        return appService.chatStream(request);
    }

    @PostMapping("/ai/execute")
    public ExecuteResponse executeAi(@Valid @RequestBody ExecuteRequest request) {
        log.info("POST /ai/execute - task={}", request.task());
        return appService.executeCode(request);
    }

    @PostMapping("/api/v1/execute")
    public ExecuteResponse execute(@Valid @RequestBody ExecuteRequest request) {
        return appService.executeCode(request);
    }

    @PostMapping("/video/create")
    public VideoCreateResponse createVideoShort(@Valid @RequestBody VideoCreateRequest request) {
        log.info("POST /video/create - topic={}", request.topic());
        return appService.createVideo(request);
    }

    @PostMapping("/api/v1/video/create")
    public VideoCreateResponse createVideo(@Valid @RequestBody VideoCreateRequest request) {
        return appService.createVideo(request);
    }

    @GetMapping("/api/v1/video/jobs/{jobId}")
    public VideoCreateResponse getVideoJobStatus(@PathVariable String jobId) {
        return appService.getVideoJobStatus(jobId);
    }

    @GetMapping("/api/v1/search")
    public Map<String, Object> search(@RequestParam String query, @RequestParam(defaultValue = "5") int topK) {
        return Map.of("query", query, "results", appService.search(query, topK));
    }

    @PostMapping("/api/v1/summarize")
    public Map<String, Object> summarize(@RequestBody Map<String, String> body) {
        String content = body.getOrDefault("content", "");
        return Map.of("summary", appService.summarize(content));
    }

    @GetMapping("/api/v1/providers")
    public List<String> getProviders() {
        return appService.getAvailableProviders();
    }

    @GetMapping("/api/v1/status")
    public Map<String, Object> getStatus() {
        return appService.getSystemStatus();
    }
}