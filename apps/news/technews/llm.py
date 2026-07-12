"""LLM integration with Langfuse observability and Ragas evaluation."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any

import requests

try:
    from langfuse import Langfuse
    from langfuse.callback import CallbackHandler as LangfuseCallbackHandler
    LANGFUSE_AVAILABLE = True
except ImportError:
    LANGFUSE_AVAILABLE = False

try:
    from ragas import evaluate
    from ragas.metrics import answer_relevancy, context_precision, faithfulness
    from ragas.llms import LangchainLLMWrapper
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from langchain_community.embeddings import OllamaEmbeddings
    from langchain_community.llms import Ollama
    RAGAS_AVAILABLE = True
except ImportError:
    RAGAS_AVAILABLE = False

from .config import Settings


LOGGER = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    langfuse_enabled: bool = False
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"
    ragas_enabled: bool = False


def get_llm_config(settings: Settings) -> LLMConfig:
    return LLMConfig(
        langfuse_enabled=getattr(settings, "langfuse_enabled", False),
        langfuse_public_key=getattr(settings, "langfuse_public_key", ""),
        langfuse_secret_key=getattr(settings, "langfuse_secret_key", ""),
        langfuse_host=getattr(settings, "langfuse_host", "https://cloud.langfuse.com"),
        ragas_enabled=getattr(settings, "ragas_enabled", False),
    )


class LLMTracer:
    """Wraps Ollama calls with Langfuse tracing."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.config = get_llm_config(settings)
        self.langfuse: Langfuse | None = None
        self.handler: Any = None

        if self.config.langfuse_enabled and LANGFUSE_AVAILABLE:
            try:
                self.langfuse = Langfuse(
                    public_key=self.config.langfuse_public_key,
                    secret_key=self.config.langfuse_secret_key,
                    host=self.config.langfuse_host,
                )
                self.handler = self.langfuse.get_llama_index_handler()
                LOGGER.info("Langfuse tracing enabled")
            except Exception as exc:
                LOGGER.warning("Failed to initialize Langfuse: %s", exc)

    def trace_summarize(
        self,
        session: requests.Session,
        title: str,
        raw_summary: str,
    ) -> str | None:
        """Call Ollama with Langfuse tracing."""
        if not self.config.langfuse_enabled or not self.handler:
            return None

        clean_raw = self._strip_html(raw_summary)
        system_prompt = self._get_system_prompt()
        prompt = f"Tiêu đề: {title}\nNội dung thô: {clean_raw}"

        try:
            trace = self.langfuse.trace(
                name="summarize_article",
                metadata={"title": title[:100], "model": self.settings.ollama_model},
            )

            generation = trace.generation(
                name="ollama_summarize",
                model=self.settings.ollama_model,
                input={"system": system_prompt, "prompt": prompt},
            )

            response = session.post(
                f"{self.settings.ollama_url.rstrip('/')}/api/generate",
                json={
                    "model": self.settings.ollama_model,
                    "prompt": prompt,
                    "system": system_prompt,
                    "stream": False,
                    "options": {"temperature": 0.0},
                },
                timeout=8.0,
            )
            response.raise_for_status()
            result = response.json()
            summary = result.get("response", "").strip()

            generation.end(
                output=summary,
                usage={
                    "input": len(prompt.split()),
                    "output": len(summary.split()),
                },
            )

            return summary if summary else None

        except Exception as exc:
            LOGGER.warning("Langfuse traced Ollama call failed: %s", exc)
            return None

    def _strip_html(self, text: str) -> str:
        import re
        return re.sub(r"<[^>]*>", "", text).strip()

    def _get_system_prompt(self) -> str:
        return (
            "Bạn là một biên tập viên tin tức công nghệ chuyên nghiệp. "
            "Nhiệm vụ của bạn là loại bỏ nội dung rác/nhiễu (quảng cáo, boilerplate, mã HTML) và "
            "tóm tắt nội dung thô thành một đoạn mô tả tiếng Việt ngắn gọn, súc tích (khoảng 2-3 câu, tối đa 80 từ). "
            "Chỉ trả về trực tiếp nội dung tóm tắt sạch, không giải thích hay thêm bớt gì khác."
        )

    def flush(self):
        if self.langfuse:
            self.langfuse.flush()


def get_langfuse_handler(settings: Settings) -> Any:
    """Return Langfuse callback handler if enabled, otherwise None."""
    tracer = LLMTracer(settings)
    return tracer.handler


class RagasEvaluator:
    """Evaluates LLM outputs using Ragas metrics."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.config = get_llm_config(settings)

    def evaluate_summaries(
        self,
        questions: list[str],
        answers: list[str],
        contexts: list[list[str]],
        ground_truths: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """Run Ragas evaluation on a set of Q&A pairs."""
        if not self.config.ragas_enabled or not RAGAS_AVAILABLE:
            LOGGER.warning("Ragas not available or not enabled")
            return None

        try:
            from datasets import Dataset
            from .metrics import update_metrics  # Import Prometheus metric updater

            data = {
                "question": questions,
                "answer": answers,
                "contexts": contexts,
            }
            if ground_truths:
                data["ground_truth"] = ground_truths

            dataset = Dataset.from_dict(data)

            llm = Ollama(model=self.settings.ollama_model)
            embeddings = OllamaEmbeddings(model=self.settings.ollama_model)

            wrapped_llm = LangchainLLMWrapper(llm)
            wrapped_embeddings = LangchainEmbeddingsWrapper(embeddings)

            metrics = [answer_relevancy, faithfulness]
            if ground_truths:
                metrics.append(context_precision)

            result = evaluate(
                dataset=dataset,
                metrics=metrics,
                llm=wrapped_llm,
                embeddings=wrapped_embeddings,
            )

            scores = {
                "answer_relevancy": result["answer_relevancy"],
                "faithfulness": result["faithfulness"],
            }
            if ground_truths:
                scores["context_precision"] = result["context_precision"]

            LOGGER.info("Ragas evaluation scores: %s", scores)

            # Push scores to Prometheus
            try:
                update_metrics(scores)
            except Exception as exc:
                LOGGER.warning("Failed to update Prometheus metrics: %s", exc)

            return scores

        except Exception as exc:
            LOGGER.error("Ragas evaluation failed: %s", exc)
            return None
