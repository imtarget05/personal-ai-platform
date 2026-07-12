"""Tests for the context manager ambiguity, clarification, and re-query flow."""

from __future__ import annotations

import asyncio
import time

from agents.context_manager import Clarification, ContextManager


class FakeMemory:
    def __init__(self, history):
        self._history = history

    def get_history(self, session_id):
        return list(self._history)


class FakeRouter:
    async def generate(self, prompt, model, system_prompt):
        return {"text": f"Trả lời dựa trên: {prompt[:80]}", "model": model, "latency": 0.1}


class FakeRAG:
    async def query(self, question, top_k=5):
        return [
            {"score": 0.85, "metadata": {"source": "Báo cáo Q2", "title": "Báo cáo Q2"}},
            {"score": 0.72, "metadata": {"source": "Tài liệu hướng dẫn", "title": "Hướng dẫn"}},
        ]


# ── Ambiguity detection ───────────────────────────────────────────────

def test_missing_referent_detection():
    cm = ContextManager()
    memory = FakeMemory([
        {"role": "user", "content": "Trong tài liệu mới, phần đó nói gì?"},
        {"role": "assistant", "content": "Mình chưa rõ bạn đang chỉ tài liệu nào."},
    ])
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Trong tài liệu mới, phần đó nói gì?", "s1", memory, kb_results=[])
    )
    assert clarification.ambiguous is True
    assert clarification.confidence <= 0.3


def test_no_kb_match_lowers_confidence():
    cm = ContextManager()
    memory = FakeMemory([])
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Tóm tắt nội dung", "s2", memory, kb_results=[])
    )
    assert clarification.ambiguous is True
    assert clarification.confidence <= 0.3


def test_explicit_reference_is_not_ambiguous():
    cm = ContextManager()
    memory = FakeMemory([
        {"role": "user", "content": "Trong tài liệu mới, báo cáo Q2 nói gì?"},
    ])
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Trong tài liệu mới, báo cáo Q2 nói gì?", "s3", memory, kb_results=[])
    )
    assert clarification.missing_referent is False
    assert clarification.ambiguous is True  # no KB match still makes it ambiguous


def test_truncation_flag():
    cm = ContextManager()
    long_text = " ".join(["từ"] * 500)
    memory = FakeMemory([
        {"role": "user", "content": long_text},
        {"role": "assistant", "content": long_text},
    ])
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Tiếp", "s4", memory, kb_results=[])
    )
    assert clarification.truncated is True
    assert clarification.confidence <= 0.5


# ── Truncated-response detection ──────────────────────────────────────

def test_truncated_request_stop_flags():
    cm = ContextManager()
    memory = FakeMemory([])
    # "tiếp" is a stop flag
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("tiếp", "s5", memory, kb_results=[])
    )
    assert clarification.truncated is True
    assert clarification.reason == "truncated_request"
    assert clarification.confidence <= 0.3
    assert len(clarification.options) == 3


def test_truncated_request_with_kb_match():
    cm = ContextManager()
    memory = FakeMemory([])
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("còn nữa", "s6", memory, kb_results=[{"score": 0.9}])
    )
    assert clarification.truncated is True
    assert clarification.confidence <= 0.3


# ── Clarification prompts ─────────────────────────────────────────────

def test_clarification_prompt_short_with_options():
    cm = ContextManager()
    clarification = Clarification(ambiguous=True, reason="missing_referent", options=[
        {"label": "Báo cáo Q2", "value": "Báo cáo Q2"},
        {"label": "Tài liệu hướng dẫn", "value": "Tài liệu hướng dẫn"},
    ])
    prompt = cm.build_clarification_prompt(clarification)
    assert "Bạn đang nói tới nội dung nào?" in prompt
    assert "Báo cáo Q2" in prompt


def test_clarification_prompt_truncated_with_options():
    cm = ContextManager()
    clarification = Clarification(ambiguous=True, reason="truncated_request", options=[
        {"label": "Tiếp tục từ đầu", "value": "Tiếp tục từ đầu"},
        {"label": "Tóm tắt phần đã đọc", "value": "Tóm tắt phần đã đọc"},
    ], truncated=True)
    prompt = cm.build_clarification_prompt(clarification)
    assert "cắt ngang" in prompt
    assert "Tiếp tục từ đầu" in prompt


# ── Re-query flow ─────────────────────────────────────────────────────

def test_resolve_with_clarification():
    cm = ContextManager()
    memory = FakeMemory([
        {"role": "user", "content": "Trong tài liệu mới, phần đó nói gì?"},
    ])
    router = FakeRouter()
    rag = FakeRAG()

    # First, detect ambiguity to create a stored clarification
    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Trong tài liệu mới, phần đó nói gì?", "s7", memory, kb_results=[])
    )
    assert clarification.ambiguous is True
    assert clarification.clarification_id != ""

    # Now resolve it
    result = asyncio.get_event_loop().run_until_complete(
        cm.resolve_with_clarification(
            clarification_id=clarification.clarification_id,
            user_choice="Báo cáo Q2",
            session_id="s7",
            memory=memory,
            router=router,
            rag=rag,
        )
    )
    assert "text" in result
    assert len(result["text"]) > 0
    assert "citations" in result
    assert len(result["citations"]) > 0
    assert result["clarification_id"] == clarification.clarification_id


def test_resolve_with_clarification_expired():
    cm = ContextManager()
    memory = FakeMemory([])
    router = FakeRouter()
    rag = FakeRAG()

    try:
        asyncio.get_event_loop().run_until_complete(
            cm.resolve_with_clarification(
                clarification_id="nonexistent",
                user_choice="Báo cáo Q2",
                session_id="s8",
                memory=memory,
                router=router,
                rag=rag,
            )
        )
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


# ── Telemetry ─────────────────────────────────────────────────────────

def test_telemetry_records():
    cm = ContextManager()
    memory = FakeMemory([
        {"role": "user", "content": "Tài liệu mới nói gì?"},
    ])
    asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("Tài liệu mới nói gì?", "s9", memory, kb_results=[{"score": 0.2}])
    )
    assert len(cm.telemetry) == 1
    assert cm.telemetry[0]["session_id"] == "s9"
    assert "confidence" in cm.telemetry[0]
    assert "decision" in cm.telemetry[0]
    assert "detection_latency_sec" in cm.telemetry[0]


def test_telemetry_re_query():
    cm = ContextManager()
    memory = FakeMemory([])
    router = FakeRouter()
    rag = FakeRAG()

    clarification = asyncio.get_event_loop().run_until_complete(
        cm.detect_ambiguity("tiếp", "s10", memory, kb_results=[])
    )
    asyncio.get_event_loop().run_until_complete(
        cm.resolve_with_clarification(
            clarification_id=clarification.clarification_id,
            user_choice="Tiếp tục từ đầu",
            session_id="s10",
            memory=memory,
            router=router,
            rag=rag,
        )
    )
    # Should have 2 telemetry entries: detection + resolve
    assert len(cm.telemetry) == 2
    assert cm.telemetry[1]["action"] == "resolve_clarification"
    assert cm.telemetry[1]["status"] == "success"
    assert "total_latency_sec" in cm.telemetry[1]