package com.personalai.platform.ai;

import com.personalai.platform.model.dto.ChatRequest;
import com.personalai.platform.model.dto.ChatResponse;
import com.personalai.platform.model.dto.ExecuteRequest;
import com.personalai.platform.model.dto.ExecuteResponse;
import com.personalai.platform.model.dto.VideoCreateRequest;
import com.personalai.platform.model.dto.VideoCreateResponse;
import reactor.core.publisher.Flux;

import java.util.List;
import java.util.Map;

/**
 * AIProvider interface — abstracts all AI capabilities.
 * Sau này đổi model sẽ không phải sửa business logic.
 */
public interface AIProvider {
    String getProviderName();
    ChatResponse chat(ChatRequest request);
    Flux<String> chatStream(ChatRequest request);
    String getDefaultModel();

    // Extended capabilities per task spec
    ExecuteResponse code(ExecuteRequest request);
    VideoCreateResponse video(VideoCreateRequest request);
    List<Map<String, Object>> search(String query, int topK);
    String summarize(String content);
}