package com.personalai.platform.application.usecase;

import com.personalai.platform.domain.port.in.CreateVideoUseCase;
import com.personalai.platform.domain.port.out.VideoGenerator;
import com.personalai.platform.model.dto.VideoCreateRequest;
import com.personalai.platform.model.dto.VideoCreateResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class CreateVideoUseCaseImpl implements CreateVideoUseCase {
    private final VideoGenerator videoGenerator;

    @Override
    public VideoCreateResponse createVideo(VideoCreateRequest request) {
        log.info("[UseCase] Create video: topic={}, duration={}s", request.topic(), request.duration());
        return videoGenerator.createVideo(request);
    }

    @Override
    public VideoCreateResponse getJobStatus(String jobId) {
        return videoGenerator.getJobStatus(jobId);
    }
}