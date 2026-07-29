package com.personalai.platform.domain.port.in;

import com.personalai.platform.model.dto.VideoCreateRequest;
import com.personalai.platform.model.dto.VideoCreateResponse;

public interface CreateVideoUseCase {
    VideoCreateResponse createVideo(VideoCreateRequest request);
    VideoCreateResponse getJobStatus(String jobId);
}