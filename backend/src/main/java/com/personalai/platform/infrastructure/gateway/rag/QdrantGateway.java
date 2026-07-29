package com.personalai.platform.infrastructure.gateway.rag;

import com.personalai.platform.config.AppConfig;
import com.personalai.platform.domain.port.out.VectorStore;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.*;

/**
 * Infrastructure adapter — implements VectorStore port.
 * Calls Qdrant REST API for vector search.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class QdrantGateway implements VectorStore {

    private final WebClient.Builder webClientBuilder;
    private final AppConfig appConfig;

    @Override
    public void ingest(String content, Map<String, Object> metadata) {
        var props = appConfig.qdrantProperties();
        try {
            List<Double> vector = getEmbedding(content);
            var point = Map.of(
                "id", UUID.randomUUID().toString(),
                "vector", vector,
                "payload", Map.of("content", content, "metadata", metadata != null ? metadata : Map.of())
            );
            var body = Map.of("points", List.of(point));
            webClientBuilder.build()
                .put()
                .uri(props.getUrl() + "/collections/" + props.getCollection() + "/points")
                .bodyValue(body)
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(props.getTimeout() != null ? props.getTimeout() : Duration.ofSeconds(10))
                .block();
            log.info("Document ingested into Qdrant");
        } catch (Exception e) {
            log.error("Failed to ingest document: {}", e.getMessage());
        }
    }

    @Override
    public List<Map<String, Object>> search(String query, int topK) {
        var props = appConfig.qdrantProperties();
        try {
            List<Double> vector = getEmbedding(query);
            var body = Map.of("vector", vector, "limit", topK, "with_payload", true);
            var response = webClientBuilder.build()
                .post()
                .uri(props.getUrl() + "/collections/" + props.getCollection() + "/points/search")
                .bodyValue(body)
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(props.getTimeout() != null ? props.getTimeout() : Duration.ofSeconds(10))
                .block();
            return extractResults(response);
        } catch (Exception e) {
            log.error("Qdrant query failed: {}", e.getMessage());
            return List.of();
        }
    }

    @Override
    public boolean checkHealth() {
        try {
            var props = appConfig.qdrantProperties();
            var response = webClientBuilder.build()
                .get()
                .uri(props.getUrl() + "/healthz")
                .retrieve()
                .bodyToMono(String.class)
                .timeout(Duration.ofSeconds(5))
                .block();
            return "ok".equalsIgnoreCase(response != null ? response.trim() : "");
        } catch (Exception e) {
            log.warn("Qdrant health check failed: {}", e.getMessage());
            return false;
        }
    }

    @SuppressWarnings("unchecked")
    private List<Double> getEmbedding(String text) {
        try {
            var ollamaProps = appConfig.gatewayProperties().getProviders().get("ollama");
            if (ollamaProps != null) {
                var body = Map.of("model", "nomic-embed-text", "prompt", text);
                var response = webClientBuilder.build()
                    .post()
                    .uri(ollamaProps.baseUrl() + "/api/embeddings")
                    .bodyValue(body)
                    .retrieve()
                    .bodyToMono(Map.class)
                    .timeout(Duration.ofSeconds(30))
                    .block();
                if (response != null && response.containsKey("embedding")) {
                    var embedding = (List<Number>) response.get("embedding");
                    return embedding.stream().map(Number::doubleValue).toList();
                }
            }
        } catch (Exception e) {
            log.warn("Failed to get embedding: {}", e.getMessage());
        }
        return new ArrayList<>(Collections.nCopies(384, 0.0));
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> extractResults(Map<String, Object> response) {
        List<Map<String, Object>> results = new ArrayList<>();
        if (response == null) return results;
        try {
            var resultMap = (Map<String, Object>) response.get("result");
            if (resultMap != null) {
                var points = (List<Map<String, Object>>) resultMap.get("points");
                if (points != null) {
                    for (var point : points) {
                        var payload = (Map<String, Object>) point.get("payload");
                        if (payload != null) results.add(payload);
                    }
                }
            }
        } catch (Exception e) {
            log.warn("Failed to extract results: {}", e.getMessage());
        }
        return results;
    }
}