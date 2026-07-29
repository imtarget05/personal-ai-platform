package com.personalai.platform.domain.port.in;

import java.util.List;
import java.util.Map;

public interface SearchKnowledgeUseCase {
    List<Map<String, Object>> search(String query, int topK);
}