package com.personalai.platform.repository;

import com.personalai.platform.model.entity.CodeGeneration;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.UUID;

@Repository
public interface CodeGenerationRepository extends JpaRepository<CodeGeneration, UUID> {
    List<CodeGeneration> findBySessionId(String sessionId);
    List<CodeGeneration> findByLanguage(String language);
    List<CodeGeneration> findByStatus(String status);
}