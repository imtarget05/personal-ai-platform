package com.personalai.platform.application.usecase;

import com.personalai.platform.domain.port.in.SearchKnowledgeUseCase;
import com.personalai.platform.domain.port.out.VectorStore;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import java.util.List;
import java.util.Map;

@Slf4j
@Service
@RequiredArgsConstructor
public class SearchKnowledgeUseCaseImpl implements SearchKnowledgeUseCase {
    private final VectorStore vectorStore;

    @Override
    public List<Map<String, Object>> search(String query, int topK) {
        log.info("[UseCase] Search: query={}, topK={}", query, topK);
        return vectorStore.search(query, topK);
    }
}