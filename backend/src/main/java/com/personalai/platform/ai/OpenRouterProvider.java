package com.personalai.platform.ai;

import com.personalai.platform.config.AppConfig;
import com.personalai.platform.model.dto.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class OpenRouterProvider implements AIProvider {

    private final WebClient.Builder webClientBuilder;
    private final AppConfig appConfig;

    @Override
    public String getProviderName() {
        return "openrouter";
    }

    @Override
    public String getDefaultModel() {
        var props = appConfig.gatewayProperties().getProviders().get("openrouter");
        return props != null ? props.model() : "anthropic/claude-3.5-sonnet";
    }

    @Override
    public ChatResponse chat(ChatRequest request) {
        var props = appConfig.gatewayProperties().getProviders().get("openrouter");
        if (props == null || props.apiKey() == null || props.apiKey().isBlank()) {
            throw new RuntimeException("OpenRouter provider not configured or missing API key");
        }

        long start = System.currentTimeMillis();
        String model = request.model() != null ? request.model() : props.model();

        var messages = List.of(Map.of("role", "user", "content", request.message()));
        var body = Map.of("model", model, "messages", messages, "stream", false);

        var response = webClientBuilder.build()
            .post()
            .uri(props.baseUrl() + "/chat/completions")
            .header("Authorization", "Bearer " + props.apiKey())
            .header("HTTP-Referer", "https://personal-ai-platform.local")
            .header("X-Title", "Personal AI Platform")
            .bodyValue(body)
            .retrieve()
            .bodyToMono(Map.class)
            .timeout(props.timeout() != null ? props.timeout() : Duration.ofSeconds(60))
            .block();

        long latency = System.currentTimeMillis() - start;
        String text = extractResponseText(response);
        long tokens = extractTotalTokens(response);

        return new ChatResponse(
            UUID.randomUUID().toString().substring(0, 8),
            request.sessionId(),
            text,
            "openrouter",
            model,
            latency,
            tokens
        );
    }

    @Override
    public Flux<String> chatStream(ChatRequest request) {
        var props = appConfig.gatewayProperties().getProviders().get("openrouter");
        if (props == null || props.apiKey() == null || props.apiKey().isBlank()) {
            return Flux.error(new RuntimeException("OpenRouter provider not configured or missing API key"));
        }

        String model = request.model() != null ? request.model() : props.model();
        var messages = List.of(Map.of("role", "user", "content", request.message()));
        var body = Map.of("model", model, "messages", messages, "stream", true);

        return webClientBuilder.build()
            .post()
            .uri(props.baseUrl() + "/chat/completions")
            .header("Authorization", "Bearer " + props.apiKey())
            .header("HTTP-Referer", "https://personal-ai-platform.local")
            .header("X-Title", "Personal AI Platform")
            .bodyValue(body)
            .retrieve()
            .bodyToFlux(String.class)
            .timeout(props.timeout() != null ? props.timeout() : Duration.ofSeconds(60))
            .filter(line -> line.startsWith("data: "))
            .map(line -> line.substring(6))
            .filter(data -> !"[DONE]".equals(data.trim()))
            .doOnError(e -> log.error("OpenRouter streaming error: {}", e.getMessage()));
    }

    @Override
    public ExecuteResponse code(ExecuteRequest request) {
        long start = System.currentTimeMillis();
        try {
            var chatReq = new ChatRequest(
                "Generate code for: " + request.task() +
                " (Language: " + (request.language() != null ? request.language() : "python") + ")",
                null, "openrouter", null, null
            );
            var chatResp = chat(chatReq);
            return new ExecuteResponse(
                chatResp.requestId(), true, chatResp.response(), "",
                System.currentTimeMillis() - start, "completed"
            );
        } catch (Exception e) {
            return new ExecuteResponse(
                UUID.randomUUID().toString().substring(0, 8),
                false, "", e.getMessage(),
                System.currentTimeMillis() - start, "error"
            );
        }
    }

    @Override
    public VideoCreateResponse video(VideoCreateRequest request) {
        try {
            var chatReq = new ChatRequest(
                "Write a video script for topic: " + request.topic() +
                " (duration: " + request.duration() + "s, style: " + request.style() + ")",
                null, "openrouter", null, null
            );
            chat(chatReq);
            return new VideoCreateResponse(UUID.randomUUID().toString(), "SCRIPT_GENERATED", "", 0);
        } catch (Exception e) {
            return new VideoCreateResponse("", "error", "", 0);
        }
    }

    @Override
    public List<Map<String, Object>> search(String query, int topK) {
        try {
            var chatReq = new ChatRequest("Search for: " + query, null, "openrouter", null, null);
            chat(chatReq);
            return List.of(Map.of("query", query, "provider", "openrouter"));
        } catch (Exception e) {
            return List.of();
        }
    }

    @Override
    public String summarize(String content) {
        try {
            var chatReq = new ChatRequest("Summarize the following:\n\n" + content, null, "openrouter", null, null);
            return chat(chatReq).response();
        } catch (Exception e) {
            return "Summarization failed: " + e.getMessage();
        }
    }

    @SuppressWarnings("unchecked")
    private String extractResponseText(Map<String, Object> response) {
        if (response == null) return "";
        try {
            var choices = (List<Map<String, Object>>) response.get("choices");
            if (choices != null && !choices.isEmpty()) {
                var message = (Map<String, Object>) choices.get(0).get("message");
                if (message != null) {
                    return (String) message.getOrDefault("content", "");
                }
            }
        } catch (Exception e) {
            log.warn("Failed to extract OpenRouter response text: {}", e.getMessage());
        }
        return "";
    }

    @SuppressWarnings("unchecked")
    private long extractTotalTokens(Map<String, Object> response) {
        if (response == null) return 0;
        try {
            var usage = (Map<String, Object>) response.get("usage");
            if (usage != null) {
                Object total = usage.get("total_tokens");
                if (total instanceof Number) return ((Number) total).longValue();
            }
        } catch (Exception e) {
            log.warn("Failed to extract token count: {}", e.getMessage());
        }
        return 0;
    }
}