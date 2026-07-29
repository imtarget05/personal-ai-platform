package com.personalai.platform.config;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.Duration;
import java.util.Map;

@Configuration
@EnableConfigurationProperties
public class AppConfig {

    public record AIProviderProperties(
        String baseUrl,
        String apiKey,
        String model,
        Duration timeout
    ) {}

    @Bean
    @ConfigurationProperties(prefix = "ai.gateway")
    public GatewayProperties gatewayProperties() {
        return new GatewayProperties();
    }

    public static class GatewayProperties {
        private String defaultProvider = "ollama";
        private Map<String, AIProviderProperties> providers;

        public String getDefaultProvider() { return defaultProvider; }
        public void setDefaultProvider(String defaultProvider) { this.defaultProvider = defaultProvider; }
        public Map<String, AIProviderProperties> getProviders() { return providers; }
        public void setProviders(Map<String, AIProviderProperties> providers) { this.providers = providers; }
    }

    @Bean
    @ConfigurationProperties(prefix = "interpreter.service")
    public InterpreterProperties interpreterProperties() {
        return new InterpreterProperties();
    }

    public static class InterpreterProperties {
        private String baseUrl = "http://openinterpreter:5000";
        private Duration timeout = Duration.ofSeconds(300);

        public String getBaseUrl() { return baseUrl; }
        public void setBaseUrl(String baseUrl) { this.baseUrl = baseUrl; }
        public Duration getTimeout() { return timeout; }
        public void setTimeout(Duration timeout) { this.timeout = timeout; }
    }

    @Bean
    @ConfigurationProperties(prefix = "montage.service")
    public MontageProperties montageProperties() {
        return new MontageProperties();
    }

    public static class MontageProperties {
        private String baseUrl = "http://openmontage:8000";
        private Duration timeout = Duration.ofSeconds(600);

        public String getBaseUrl() { return baseUrl; }
        public void setBaseUrl(String baseUrl) { this.baseUrl = baseUrl; }
        public Duration getTimeout() { return timeout; }
        public void setTimeout(Duration timeout) { this.timeout = timeout; }
    }

    @Bean
    @ConfigurationProperties(prefix = "qdrant")
    public QdrantProperties qdrantProperties() {
        return new QdrantProperties();
    }

    public static class QdrantProperties {
        private String url = "http://localhost:6333";
        private String collection = "documents";
        private Duration timeout = Duration.ofSeconds(10);

        public String getUrl() { return url; }
        public void setUrl(String url) { this.url = url; }
        public String getCollection() { return collection; }
        public void setCollection(String collection) { this.collection = collection; }
        public Duration getTimeout() { return timeout; }
        public void setTimeout(Duration timeout) { this.timeout = timeout; }
    }
}