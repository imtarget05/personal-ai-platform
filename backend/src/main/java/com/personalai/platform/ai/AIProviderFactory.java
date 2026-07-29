package com.personalai.platform.ai;

import com.personalai.platform.config.AppConfig;
import jakarta.annotation.PostConstruct;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

@Slf4j
@Service
@RequiredArgsConstructor
public class AIProviderFactory {

    private final List<AIProvider> providerList;
    private final AppConfig appConfig;
    private final Map<String, AIProvider> providerMap = new ConcurrentHashMap<>();

    @PostConstruct
    public void init() {
        for (AIProvider provider : providerList) {
            providerMap.put(provider.getProviderName().toLowerCase(), provider);
            log.info("Registered AI provider: {}", provider.getProviderName());
        }
    }

    public AIProvider getProvider(String name) {
        if (name == null || name.isBlank()) {
            return getDefaultProvider();
        }
        AIProvider provider = providerMap.get(name.toLowerCase());
        if (provider == null) {
            log.warn("Provider '{}' not found, falling back to default", name);
            return getDefaultProvider();
        }
        return provider;
    }

    public AIProvider getDefaultProvider() {
        String defaultName = appConfig.gatewayProperties().getDefaultProvider();
        AIProvider provider = providerMap.get(defaultName.toLowerCase());
        if (provider == null) {
            log.warn("Default provider '{}' not registered, using first available", defaultName);
            return providerList.isEmpty() ? null : providerList.get(0);
        }
        return provider;
    }

    public List<String> getAvailableProviders() {
        return providerMap.keySet().stream().sorted().toList();
    }
}