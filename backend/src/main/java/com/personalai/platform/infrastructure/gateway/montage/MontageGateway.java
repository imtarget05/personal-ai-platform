package com.personalai.platform.infrastructure.gateway.montage;

import com.personalai.platform.config.AppConfig;
import com.personalai.platform.domain.port.out.VideoGenerator;
import com.personalai.platform.model.dto.VideoCreateRequest;
import com.personalai.platform.model.dto.VideoCreateResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.Map;

/**
 * Infrastructure adapter — implements VideoGenerator port.
 * Calls OpenMontage service via HTTP.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class MontageGateway implements VideoGenerator {

    private final WebClient.Builder webClientBuilder;
    private final AppConfig appConfig;

    @Override
    public VideoCreateResponse createVideo(VideoCreateRequest request) {
        var props = appConfig.montageProperties();
        try {
            var body = Map.of(
                "topic", request.topic(),
                "duration", request.duration(),
                "style", request.style() != null ? request.style() : "explainer",
                "language", request.language() != null ? request.language() : "en",
                "voice", request.voice() != null ? request.voice() : "default"
            );
            var response = webClientBuilder.build()
                .post()
                .uri(props.getBaseUrl() + "/api/video/create")
                .bodyValue(body)
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(props.getTimeout() != null ? props.getTimeout() : Duration.ofSeconds(600))
                .block();

            String jobId = response != null ? (String) response.getOrDefault("job_id", "") : "";
            String status = response != null ? (String) response.getOrDefault("status", "pending") : "error";
            String outputUrl = response != null ? (String) response.getOrDefault("output_url", "") : "";
            int progress = response != null ? (Integer) response.getOrDefault("progress", 0) : 0;
            return new VideoCreateResponse(jobId, status, outputUrl, progress);
        } catch (Exception e) {
            log.error("Video creation failed: {}", e.getMessage());
            return new VideoCreateResponse("", "error", "", 0);
        }
    }

    @Override
    public VideoCreateResponse getJobStatus(String jobId) {
        var props = appConfig.montageProperties();
        try {
            var response = webClientBuilder.build()
                .get()
                .uri(props.getBaseUrl() + "/api/video/jobs/" + jobId)
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(Duration.ofSeconds(30))
                .block();

            String status = response != null ? (String) response.getOrDefault("status", "unknown") : "error";
            String outputUrl = response != null ? (String) response.getOrDefault("output_url", "") : "";
            int progress = response != null ? (Integer) response.getOrDefault("progress", 0) : 0;
            return new VideoCreateResponse(jobId, status, outputUrl, progress);
        } catch (Exception e) {
            log.error("Failed to get video job status: {}", e.getMessage());
            return new VideoCreateResponse(jobId, "error", "", 0);
        }
    }

    @Override
    public String getStatus() {
        try {
            var props = appConfig.montageProperties();
            var response = webClientBuilder.build()
                .get()
                .uri(props.getBaseUrl() + "/api/health")
                .retrieve()
                .bodyToMono(Map.class)
                .timeout(Duration.ofSeconds(5))
                .block();
            return response != null ? "healthy" : "unknown";
        } catch (Exception e) {
            log.warn("Montage health check failed: {}", e.getMessage());
            return "unreachable";
        }
    }
}