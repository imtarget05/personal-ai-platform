package com.personalai.platform.infrastructure.gateway.interpreter;

import com.personalai.platform.config.AppConfig;
import com.personalai.platform.domain.port.out.CodeExecutor;
import com.personalai.platform.model.dto.ExecuteRequest;
import com.personalai.platform.model.dto.ExecuteResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

/**
 * Infrastructure adapter — implements CodeExecutor port.
 * Calls OpenInterpreter service via HTTP.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class InterpreterGateway implements CodeExecutor {

    private final WebClient.Builder webClientBuilder;
    private final AppConfig appConfig;

    @Override
    public ExecuteResponse execute(ExecuteRequest request) {
        var props = appConfig.interpreterProperties();
        long start = System.currentTimeMillis();

        try {
            var body = Map.of(
                "task", request.task(),
                "language", request.language() != null ? request.language() : "python",
                "directory", request.directory() != null ? request.directory() : "",
                "parameters", request.parameters() != null ? request.parameters() : Map.of()
            );

            var response = webClientBuilder.build()
                .post()
                .uri(props.getBaseUrl() + "/api/execute")
                .bodyValue(body)
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(props.getTimeout() != null ? props.getTimeout() : Duration.ofSeconds(300))
                .block();

            long elapsed = System.currentTimeMillis() - start;
            boolean success = response != null && Boolean.TRUE.equals(response.get("success"));
            String output = response != null ? (String) response.getOrDefault("output", "") : "";
            String error = response != null ? (String) response.getOrDefault("error", "") : "";

            return new ExecuteResponse(
                UUID.randomUUID().toString().substring(0, 8),
                success, output, error, elapsed,
                success ? "completed" : "failed"
            );
        } catch (Exception e) {
            log.error("Interpreter execution failed: {}", e.getMessage());
            long elapsed = System.currentTimeMillis() - start;
            return new ExecuteResponse(
                UUID.randomUUID().toString().substring(0, 8),
                false, "", "Interpreter service error: " + e.getMessage(),
                elapsed, "error"
            );
        }
    }

    @Override
    public String getStatus() {
        try {
            var props = appConfig.interpreterProperties();
            var response = webClientBuilder.build()
                .get()
                .uri(props.getBaseUrl() + "/api/health")
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(Duration.ofSeconds(5))
                .block();
            return response != null ? "healthy" : "unknown";
        } catch (Exception e) {
            log.warn("Interpreter health check failed: {}", e.getMessage());
            return "unreachable";
        }
    }
}