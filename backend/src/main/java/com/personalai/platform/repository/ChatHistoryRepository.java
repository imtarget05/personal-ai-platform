package com.personalai.platform.repository;

import com.personalai.platform.model.entity.ChatHistory;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

@Repository
public interface ChatHistoryRepository extends JpaRepository<ChatHistory, UUID> {
    List<ChatHistory> findBySessionIdOrderByCreatedAtAsc(String sessionId);
    Page<ChatHistory> findBySessionId(String sessionId, Pageable pageable);

    @Modifying
    @Query("delete from ChatHistory c where c.createdAt < :date")
    void deleteOlderThan(@Param("date") LocalDateTime date);
}