"""Context Manager — ambiguity detection, clarification, re-query with telemetry."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ── Detection signals ──────────────────────────────────────────────────

# Vietnamese referent pronouns — ambiguous if no explicit document name
REFERENT_SIGNALS: List[str] = [
    "phần đó", "nội dung đó", "mục đó",
    "tài liệu mới", "bài đó", "đó", "vừa rồi",
    "chỗ đó", "đoạn đó", "ý đó", "phần trên",
]

# Explicit document references — not ambiguous
EXPLICIT_REFS: List[str] = [
    "báo cáo q2", "tài liệu hướng dẫn", "hướng dẫn",
    "báo cáo", "tài liệu", "docs", "document",
    "file", "pdf", "word", "excel",
]

# Stop-word indicators that the previous response was truncated / incomplete
TRUNCATED_STOP_FLAGS: List[str] = [
    "tiếp", "tiếp theo", "còn nữa", "còn tiếp",
    "nốt", "hết chưa", "xong chưa", "cắt ngang",
    "thiếu", "mất", "chưa đủ", "chưa xong",
    "continue", "more", "next", "go on",
]


@dataclass
class Clarification:
    """Result of ambiguity detection."""
    ambiguous: bool
    reason: str
    options: List[Dict[str, str]] = field(default_factory=list)
    confidence: float = 1.0
    truncated: bool = False
    missing_referent: bool = False
    # Fields set by re-query flow
    resolved: bool = False
    clarification_id: str = ""


class ContextManager:
    """
    Detect ambiguity → ask user → re-query KB/LLM → return with citations.

    Full flow::

        1. detect_ambiguity(request, session_id, memory, kb_results)
           → Clarification(ambiguous=True/False, reason, options, confidence)

        2. If ambiguous:
             build_clarification_prompt(clarification) → str
             return prompt to user

        3. User responds → POST /api/v1/clarify with clarification_id + choice
           → resolve_with_clarification(…) → re-query KB + LLM
           → return {"text", "citations", "model_used"}
    """

    def __init__(self, history_max_tokens: int = 4000):
        self.history_max_tokens = history_max_tokens
        self._telemetry: List[Dict[str, Any]] = []
        self._active_clarifications: Dict[str, Clarification] = {}
        self._last_refresh_ts: float = 0.0
        self._kb_refresh_interval = float(os.getenv("CONTEXT_KB_REFRESH_INTERVAL", "3600.0"))

    # ── Public API ────────────────────────────────────────────────────

    async def detect_ambiguity(
        self,
        request: str,
        session_id: str,
        memory: Any,
        kb_results: Optional[List[Dict[str, Any]]] = None,
    ) -> Clarification:
        """
        Decide whether to ask the user for clarification.

        Heuristics:
        - missing explicit referents in the latest user turn
        - low KB match confidence / count
        - long context -> risk of stale / truncated answers
        - truncated-response stop flags
        """
        start_ts = time.time()
        raw_history = memory.get_history(session_id) if memory else []
        history = self._pack_history(raw_history, max_turns=3, max_tokens=self.history_max_tokens)
        last_user = next((m["content"] for m in reversed(history) if m.get("role") == "user"), request)
        last_assistant = next((m["content"] for m in reversed(history) if m.get("role") == "assistant"), "")

        # 1) Referent signal detection
        has_signal = any(s in last_user.lower() for s in REFERENT_SIGNALS)
        has_explicit = any(s in last_user.lower() for s in EXPLICIT_REFS)
        missing_referent = has_signal and not has_explicit

        # 2) KB match heuristics
        kb_count = len(kb_results or [])
        kb_top_score = kb_results[0].get("score", 0.0) if kb_results else 0.0

        # 3) Truncated-response detection: stop flags in current request
        truncated_request = any(f in request.lower() for f in TRUNCATED_STOP_FLAGS)

        # 4) Long-context truncation risk
        user_len = len(last_user)
        assistant_len = len(last_assistant)
        long_context = user_len > 800 or assistant_len > 4000

        # ── Combine signals ─────────────────────────────────────
        confidence = 1.0
        reason = ""
        options: List[Dict[str, str]] = []

        if missing_referent:
            confidence = max(0.2, min(0.55, 0.2 + kb_count * 0.05 + kb_top_score * 0.3))
            reason = "missing_referent"
            options = [
                {"label": "Báo cáo Q2", "value": "Báo cáo Q2"},
                {"label": "Tài liệu hướng dẫn", "value": "Tài liệu hướng dẫn"},
                {"label": "Tất cả tài liệu mới nhất", "value": "Tất cả tài liệu mới nhất"},
            ]

        if truncated_request:
            reason = reason or "truncated_request"
            # Force low confidence if user is asking for continuation
            confidence = min(confidence, 0.3)
            if not options:
                options = [
                    {"label": "Tiếp tục từ đầu", "value": "Tiếp tục từ đầu"},
                    {"label": "Tóm tắt phần đã đọc", "value": "Tóm tắt phần đã đọc"},
                    {"label": "Bắt đầu lại từ đoạn bị cắt", "value": "Bắt đầu lại từ đoạn bị cắt"},
                ]

        if kb_count == 0 and not reason:
            confidence = 0.3
            reason = "no_kb_match"
            options = [
                {"label": "Báo cáo Q2", "value": "Báo cáo Q2"},
                {"label": "Tài liệu hướng dẫn", "value": "Tài liệu hướng dẫn"},
                {"label": "Nội dung mới nhất", "value": "Nội dung mới nhất"},
            ]

        if long_context:
            confidence = min(confidence, 0.5)
            if not reason:
                reason = "long_context"
                options = [
                    {"label": "Tóm tắt lịch sử", "value": "Tóm tắt lịch sử"},
                    {"label": "Chỉ trả lời dựa trên tin cuối", "value": "Chỉ trả lời dựa trên tin cuối"},
                ]

        truncated = bool(truncated_request or long_context)

        clarification = Clarification(
            ambiguous=bool(missing_referent or truncated_request or kb_count == 0 or confidence < 0.4),
            reason=reason or "low_confidence",
            options=options,
            confidence=confidence,
            truncated=truncated,
            missing_referent=missing_referent,
        )

        # Store active clarification for callback
        if clarification.ambiguous and options:
            cid = f"clr:{session_id}:{int(time.time())}"
            clarification.clarification_id = cid
            self._active_clarifications[cid] = clarification

        # Telemetry
        latency = time.time() - start_ts
        self._record(
            session_id=session_id,
            request=request,
            confidence=confidence,
            missing_referent=missing_referent,
            truncated=truncated,
            truncated_request=truncated_request,
            long_context=long_context,
            kb_count=kb_count,
            kb_top_score=kb_top_score,
            reason=reason,
            decision="ask_user" if clarification.ambiguous else "auto_continue",
            detection_latency_sec=round(latency, 4),
        )

        return clarification

    def build_clarification_prompt(self, clarification: Clarification) -> str:
        """Build a short, low-friction clarification question."""
        prefix = ""
        if clarification.truncated:
            prefix = "Ngữ cảnh hơi dài hoặc có vẻ bị cắt ngang, mình rút gọn trước. "

        if clarification.options:
            lines = [f"{prefix}Bạn đang nói tới nội dung nào?"]
            labels = [chr(65 + i) for i in range(len(clarification.options))]
            for label, opt in zip(labels, clarification.options):
                lines.append(f"{label}: {opt['label']}")
            lines.append("Hoặc ghi rõ tên tài liệu.")
            return "\n".join(lines)

        return f"{prefix}Bạn có thể cung cấp thêm tham chiếu/tên tài liệu không?"

    async def resolve_with_clarification(
        self,
        clarification_id: str,
        user_choice: str,
        session_id: str,
        memory: Any,
        router: Any,
        rag: Any,
    ) -> Dict[str, Any]:
        """
        After receiving the user's answer, re-query KB + LLM and return
        a result with citations and telemetry.
        """
        start_ts = time.time()
        clarification = self._active_clarifications.pop(clarification_id, None)
        if not clarification:
            raise ValueError(f"Unknown or expired clarification: {clarification_id}")

        # Pack full history (up to 6 turns) with summarization if needed
        raw_history = memory.get_history(session_id) if memory else []
        full_context = self._summarize_if_needed(raw_history, limit_chars=3000)

        # Build the re-query search terms: original request + user's explicit choice
        search_query = f"{clarification.options[0]['value'] if clarification.options else ''} {user_choice}".strip()
        if not search_query:
            search_query = user_choice

        # Re-query KB with the resolved document name
        kb_results = []
        try:
            kb_results = await rag.query(search_query, top_k=5) if rag else []
        except Exception as exc:
            logger.warning("RAG re-query failed: %s", exc)

        # Build the re-query LLM prompt
        rerank_prompt = (
            "Dựa vào lịch sử hội thoại và tham chiếu vừa được cung cấp, "
            "hãy trả lời câu hỏi của người dùng một cách chính xác, "
            "kèm trích dẫn nguồn nếu có.\n\n"
            f"--- Lịch sử hội thoại (tóm tắt) ---\n{full_context}\n\n"
            f"--- Câu hỏi gốc ---\n{clarification.options[0] if clarification.options else ''}\n\n"
            f"--- Tham chiếu người dùng xác nhận ---\n{user_choice}\n\n"
            "Trả lời ngắn gọn, kèm trích dẫn nguồn (nếu có)."
        )

        try:
            result = await router.generate(
                prompt=rerank_prompt,
                model="qwen2.5:7b",
                system_prompt=(
                    "Bạn là assistant trả lời dựa trên tài liệu và internal knowledge. "
                    "Luôn trích dẫn nguồn (tên tài liệu, section) nếu có."
                ),
            )
        except Exception as exc:
            logger.warning("LLM re-query failed: %s", exc)
            total_latency = time.time() - start_ts
            self._record(
                session_id=session_id,
                action="resolve_clarification",
                clarification_id=clarification_id,
                user_choice=user_choice,
                status="failed",
                error=str(exc),
                total_latency_sec=round(total_latency, 4),
            )
            raise

        # Extract citations from KB
        cites: List[str] = []
        for d in kb_results[:3]:
            meta = d.get("metadata") or {}
            source = meta.get("source") or meta.get("title") or ""
            if source:
                cites.append(source)

        total_latency = time.time() - start_ts

        # Telemetry for successful re-query
        self._record(
            session_id=session_id,
            action="resolve_clarification",
            clarification_id=clarification_id,
            user_choice=user_choice,
            status="success",
            kb_results_count=len(kb_results),
            citations=cites,
            total_latency_sec=round(total_latency, 4),
        )

        return {
            "text": result.get("text", ""),
            "citations": cites,
            "model_used": result.get("model", ""),
            "latency_sec": result.get("latency", total_latency),
            "clarification_id": clarification_id,
        }

    async def cancel_clarification(self, clarification_id: str) -> bool:
        """Cancel a pending clarification."""
        return self._active_clarifications.pop(clarification_id, None) is not None

    # ── Internal helpers ──────────────────────────────────────────────

    def _pack_history(
        self,
        history: List[Dict[str, Any]],
        max_turns: int = 3,
        max_tokens: int = 4000,
    ) -> List[Dict[str, Any]]:
        """Return the most recent up-to-max-turns exchanges, token-bound."""
        recent = history[-max_turns * 2:]
        packed: List[Dict[str, Any]] = []
        tokens = 0
        for msg in reversed(recent):
            content = msg.get("content", "")
            tokens += len(content.split())
            if tokens > max_tokens:
                break
            packed.append(msg)
        return list(reversed(packed))

    def _summarize_if_needed(
        self,
        history: List[Dict[str, Any]],
        limit_chars: int = 3000,
    ) -> str:
        """
        Merge history into a condensed string. If too long, take the
        tail end (most recent content) to preserve the most recent context.
        """
        parts: List[str] = []
        for msg in history:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if role in ("user", "assistant"):
                parts.append(f"[{role}] {content}")
        merged = "\n".join(parts)
        if len(merged) <= limit_chars:
            return merged
        # Take the tail (most recent) portion
        return merged[-limit_chars:]

    def _record(self, **payload: Any) -> None:
        entry = {"ts": time.time(), **payload}
        self._telemetry.append(entry)
        if len(self._telemetry) > 5000:
            self._telemetry = self._telemetry[-5000:]
        logger.info("CM telemetry: %s", entry)

    @property
    def telemetry(self) -> List[Dict[str, Any]]:
        return list(self._telemetry)

    @property
    def active_clarifications(self) -> Dict[str, Clarification]:
        return dict(self._active_clarifications)