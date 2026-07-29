package com.personalai.platform.ai;

import com.personalai.platform.config.AppConfig;
import com.personalai.platform.model.dto.ChatRequest;
import com.personalai.platform.model.dto.ChatResponse;
import com.personalai.platform.model.dto.ExecuteRequest;
import com.personalai.platform.model.dto.ExecuteResponse;
import com.personalai.platform.model.dto.VideoCreateRequest;
import com.personalai.platform.model.dto.VideoCreateResponse;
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
public class OllamaProvider implements AIProvider {

    private final WebClient.Builder webClientBuilder;
    private final AppConfig appConfig;

    @Override
    public String getProviderName() {
        return "ollama";
    }

    @Override
    public String getDefaultModel() {
        var props = appConfig.gatewayProperties().getProviders().get("ollama");
        return props != null ? props.model() : "qwen2.5:14b";
    }

    @Override
    public ChatResponse chat(ChatRequest request) {
        var props = appConfig.gatewayProperties().getProviders().get("ollama");
        if (props == null) {
            throw new RuntimeException("Ollama provider not configured");
        }

        long start = System.currentTimeMillis();
        String model = request.model() != null ? request.model() : props.model();

        var body = Map.of(
            "model", model,
            "prompt", request.message(),
            "stream", false
        );

        var response = webClientBuilder.build()
            .post()
            .uri(props.baseUrl() + "/api/generate")
            .bodyValue(body)
            .retrieve()
            .bodyToMono(Map.class)
            .timeout(props.timeout() != null ? props.timeout() : Duration.ofSeconds(120))
            .block();

        long latency = System.currentTimeMillis() - start;
        String text = response != null ? (String) response.getOrDefault("response", "") : "";
        Object tokensObj = response != null ? response.get("eval_count") : null;
        long tokens = tokensObj instanceof Number ? ((Number) tokensObj).longValue() : 0;

        return new ChatResponse(
            UUID.randomUUID().toString().substring(0, 8),
            request.sessionId(),
            text,
            "ollama",
            model,
            latency,
            tokens
        );
    }

    @Override
    public Flux<String> chatStream(ChatRequest request) {
        var props = appConfig.gatewayProperties().getProviders().get("ollama");
        if (props == null) {
            return Flux.error(new RuntimeException("Ollama provider not configured"));
        }

        String model = request.model() != null ? request.model() : props.model();
        var body = Map.of(
            "model", model,
            "prompt", request.message(),
            "stream", true
        );

        return webClientBuilder.build()
            .post()
            .uri(props.baseUrl() + "/api/generate")
            .bodyValue(body)
            .retrieve()
            .bodyToFlux(Map.class)
            .timeout(props.timeout() != null ? props.timeout() : Duration.ofSeconds(120))
            .map(chunk -> (String) chunk.getOrDefault("response", ""))
            .doOnError(e -> log.error("Ollama streaming error: {}", e.getMessage()));
    }

    @Override
    public ExecuteResponse code(ExecuteRequest request) {
        // Use chat to generate code, then return as execution response
        long start = System.currentTimeMillis();
        try {
            var chatReq = new ChatRequest(
                "Generate code for: " + request.task() +
                " (Language: " + (request.language() != null ? request.language() : "python") + ")",
                null, "ollama", null, null
            );
            var chatResp = chat(chatReq);
            return new ExecuteResponse(
                chatResp.requestId(),
                true,
                chatResp.response(),
                "",
                System.currentTimeMillis() - start,
                "completed"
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
        // Ollama doesn't generate video directly — return a script suggestion
        try {
            var chatReq = new ChatRequest(
                "Write a video script for topic: " + request.topic() +
                " (duration: " + request.duration() + "s, style: " + request.style() + ")",
                null, "ollama", null, null
            );
            chat(chatReq);
            return new VideoCreateResponse(UUID.randomUUID().toString(), "SCRIPT_GENERATED", "", 0);
        } catch (Exception e) {
            return new VideoCreateResponse("", "error", "", 0);
        }
    }

    @Override
    @SuppressWarnings("unchecked")
    public List<Map<String, Object>> search(String query, int topK) {
        // Delegate to RAG via chat-based search
        try {
            var chatReq = new ChatRequest("Search for: " + query, null, "ollama", null, null);
            chat(chatReq);
            return List.of(Map.of("query", query, "provider", "ollama"));
        } catch (Exception e) {
            return List.of();
        }
    }

    @Override
    public String summarize(String content) {
        try {
            var chatReq = new ChatRequest(
                "Summarize the following:\n\n" + content,
                null, "ollama", null, null
            );
            return chat(chatReq).response();
        } catch (Exception e) {
            return "Summarization failed: " + e.getMessage();
        }
    }
}