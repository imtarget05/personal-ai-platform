#!/usr/bin/env python3
"""
Unified LLM Router — Personal AI Platform
Integrates: Ollama (Qwen 72B, DeepSeek 33B, Llama 70B), Hugging Face, OpenAI, Anthropic, OpenRouter
Supports: Large models (70B+), quantization, GPU offloading, streaming, batch processing
"""

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Callable, AsyncIterator

import httpx

# Load environment
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Optional: LiteLLM for unified provider interface
try:
    import litellm
    LITELLM_AVAILABLE = True
except ImportError:
    LITELLM_AVAILABLE = False

# Optional: Hugging Face transformers
try:
    from transformers import AutoTokenizer, AutoModelForCausalLM
    import torch
    HF_TRANSFORMERS_AVAILABLE = True
except ImportError:
    HF_TRANSFORMERS_AVAILABLE = False

logger = logging.getLogger(__name__)

# ═══════════════════════════════════════════════════════════════
# Model State Manager Integration
# ═══════════════════════════════════════════════════════════════

from pathlib import Path

# Real cost tracking (shared package, JSON-persisted)
try:
    from shared.cost_tracker import get_cost_tracker, estimate_tokens
except ImportError:
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "shared-python"))
    try:
        from shared.cost_tracker import get_cost_tracker, estimate_tokens
    except ImportError:
        get_cost_tracker = None  # type: ignore[assignment]
        def estimate_tokens(text: str) -> int:  # type: ignore[no-redef]
            return max(1, len(text) // 4) if text else 0

def _check_model_ready(model_name: str) -> bool:
    """Check if GPT-OSS model is ready for inference."""
    model_path = Path(os.getenv("HF_LOCAL_MODEL_PATH", "./models/gpt-oss-20b"))
    config_file = model_path / "config.json"
    return config_file.exists()

def _get_context_window(model_name: str) -> int:
    """Get max context window for model."""
    if "2m" in model_name:
        return 2000000
    if "gpt-oss" in model_name:
        return 131072
    return 32768

# ═══════════════════════════════════════════════════════════════
# Configuration
# ═══════════════════════════════════════════════════════════════

@dataclass
class ModelConfig:
    name: str
    provider: str  # ollama, huggingface, openai, anthropic, openrouter, groq, local, vllm
    model_id: str  # e.g., "qwen2.5:72b", "deepseek-coder:33b", "meta-llama/Llama-3.3-70B"
    endpoint: str
    api_key: Optional[str] = None
    max_tokens: int = 4096
    temperature: float = 0.7
    context_window: int = 32768
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0
    quantization: Optional[str] = None  # q4_k_m, q5_k_m, q8_0, fp16, int8
    gpu_layers: Optional[int] = None
    enabled: bool = True
    priority: int = 100  # Lower = higher priority
    size_billion: float = 0.0  # Model size in billions of parameters
    capabilities: List[str] = field(default_factory=list)  # coding, reasoning, multilingual, vision
    is_local: bool = False  # True if runs locally
    rope_scaling: Optional[Dict[str, Any]] = None  # For extended context: {"type": "yarn", "factor": 16.0}


# ═══════════════════════════════════════════════════════════════
# Default Models — Large Models (70B+) + Hugging Face
# ═══════════════════════════════════════════════════════════════

DEFAULT_MODELS = [
    # ─── Local Large Models (Ollama) — Zero cost, highest priority ───
    
    # Qwen 2.5 Family (72B - flagship)
    ModelConfig(
        name="qwen2.5-72b",
        provider="ollama",
        model_id="qwen2.5:72b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=131072,
        quantization="q4_k_m",
        gpu_layers=35,  # Offload 35 layers to GPU
        priority=5,
        size_billion=72.0,
        capabilities=["reasoning", "multilingual", "coding", "math", "long-context"],
        is_local=True,
    ),
    ModelConfig(
        name="qwen2.5-32b",
        provider="ollama",
        model_id="qwen2.5:32b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=131072,
        quantization="q4_k_m",
        gpu_layers=30,
        priority=8,
        size_billion=32.0,
        capabilities=["reasoning", "multilingual", "coding", "math"],
        is_local=True,
    ),
    ModelConfig(
        name="qwen2.5-14b",
        provider="ollama",
        model_id="qwen2.5:14b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=32768,
        quantization="q4_k_m",
        gpu_layers=25,
        priority=10,
        size_billion=14.0,
        capabilities=["reasoning", "multilingual", "coding"],
        is_local=True,
    ),
    
    # DeepSeek Family (33B+ - coding specialist)
    ModelConfig(
        name="deepseek-coder-33b",
        provider="ollama",
        model_id="deepseek-coder:33b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=16384,
        quantization="q4_k_m",
        gpu_layers=30,
        priority=7,
        size_billion=33.0,
        capabilities=["coding", "reasoning", "math"],
        is_local=True,
    ),
    ModelConfig(
        name="deepseek-r1-70b",
        provider="ollama",
        model_id="deepseek-r1:70b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=131072,
        quantization="q4_k_m",
        gpu_layers=35,
        priority=6,
        size_billion=70.0,
        capabilities=["reasoning", "coding", "math", "long-context"],
        is_local=True,
    ),
    ModelConfig(
        name="deepseek-coder-8b",
        provider="ollama",
        model_id="deepseek-coder:8b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=16384,
        quantization="q4_k_m",
        gpu_layers=20,
        priority=15,
        size_billion=8.0,
        capabilities=["coding"],
        is_local=True,
    ),
    
    # Llama 3.3 Family (70B - general purpose)
    ModelConfig(
        name="llama3.3-70b",
        provider="ollama",
        model_id="llama3.3:70b",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=131072,
        quantization="q4_k_m",
        gpu_layers=35,
        priority=9,
        size_billion=70.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context"],
        is_local=True,
    ),
    ModelConfig(
        name="llama3.2-8b",
        provider="ollama",
        model_id="llama3.2",
        endpoint=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        context_window=128000,
        quantization="q4_k_m",
        gpu_layers=20,
        priority=20,
        size_billion=8.0,
        capabilities=["reasoning", "multilingual"],
        is_local=True,
    ),
    
    # ─── vLLM Models (OpenAI-compatible local inference) ───
    # vLLM provides high-throughput serving with PagedAttention
    # Default endpoint: http://localhost:8000 (configurable via VLLM_BASE_URL)
    ModelConfig(
        name="vllm-qwen2.5-72b",
        provider="vllm",
        model_id="Qwen/Qwen2.5-72B-Instruct",
        endpoint=os.getenv("VLLM_BASE_URL", "http://localhost:8000"),
        context_window=131072,
        priority=10,
        size_billion=72.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context"],
        is_local=True,
    ),
    ModelConfig(
        name="vllm-deepseek-r1",
        provider="vllm",
        model_id="deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        endpoint=os.getenv("VLLM_BASE_URL", "http://localhost:8000"),
        context_window=32768,
        priority=11,
        size_billion=32.0,
        capabilities=["reasoning", "math", "coding"],
        is_local=True,
    ),
    ModelConfig(
        name="vllm-llama3.3-8b",
        provider="vllm",
        model_id="meta-llama/Llama-3.3-8B-Instruct",
        endpoint=os.getenv("VLLM_BASE_URL", "http://localhost:8000"),
        context_window=131072,
        priority=12,
        size_billion=8.0,
        capabilities=["reasoning", "multilingual"],
        is_local=True,
    ),
    
    # ─── Hugging Face Models (Inference API + Local) ───
    ModelConfig(
        name="hf-llama-3.3-70b",
        provider="huggingface",
        model_id="meta-llama/Llama-3.3-70B-Instruct",
        endpoint=os.getenv("HF_INFERENCE_URL", "https://api-inference.huggingface.co/models"),
        api_key=os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN"),
        context_window=131072,
        priority=30,
        size_billion=70.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context"],
        is_local=False,
    ),
    ModelConfig(
        name="hf-qwen-2.5-72b",
        provider="huggingface",
        model_id="Qwen/Qwen2.5-72B-Instruct",
        endpoint=os.getenv("HF_INFERENCE_URL", "https://api-inference.huggingface.co/models"),
        api_key=os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN"),
        context_window=131072,
        priority=31,
        size_billion=72.0,
        capabilities=["reasoning", "multilingual", "coding", "math", "long-context"],
        is_local=False,
    ),
    ModelConfig(
        name="hf-deepseek-r1",
        provider="huggingface",
        model_id="deepseek-ai/DeepSeek-R1",
        endpoint=os.getenv("HF_INFERENCE_URL", "https://api-inference.huggingface.co/models"),
        api_key=os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN"),
        context_window=131072,
        priority=32,
        size_billion=70.0,
        capabilities=["reasoning", "coding", "math"],
        is_local=False,
    ),
    ModelConfig(
        name="hf-mistral-large",
        provider="huggingface",
        model_id="mistralai/Mistral-Large-Instruct-2411",
        endpoint=os.getenv("HF_INFERENCE_URL", "https://api-inference.huggingface.co/models"),
        api_key=os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN"),
        context_window=131072,
        priority=33,
        size_billion=123.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context"],
        is_local=False,
    ),
    ModelConfig(
        name="hf-qwen-coder-32b",
        provider="huggingface",
        model_id="Qwen/Qwen2.5-Coder-32B-Instruct",
        endpoint=os.getenv("HF_INFERENCE_URL", "https://api-inference.huggingface.co/models"),
        api_key=os.getenv("HF_TOKEN") or os.getenv("HUGGING_FACE_HUB_TOKEN"),
        context_window=32768,
        priority=34,
        size_billion=32.0,
        capabilities=["coding", "reasoning"],
        is_local=False,
    ),
    
    # ─── GPT-OSS Models (OpenAI - Apache 2.0 - LOCAL ONLY) ───
    # gpt-oss-20b: ~20B parameters, 128k context - reasoning & multilingual
    # Download from: https://huggingface.co/openai/gpt-oss-20b
    # Run locally with: transformers + 4bit quantization (works on 24GB RAM)
    ModelConfig(
        name="gpt-oss-20b",
        provider="local",  # Local Hugging Face inference
        model_id="openai/gpt-oss-20b",
        endpoint="",  # No endpoint needed for local
        context_window=131072,
        quantization="q4_k_m",
        priority=12,
        size_billion=20.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context"],
        is_local=True,
    ),
    # gpt-oss-20b-extended: With YaRN RoPE scaling for 2M context
    # Supported via Transformers with scaling_factors
    ModelConfig(
        name="gpt-oss-20b-2m",
        provider="local",
        model_id="openai/gpt-oss-20b",
        endpoint="",
        context_window=2000000,  # 2M context
        quantization="q4_k_m",
        priority=11,  # Higher priority for long-context
        size_billion=20.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context-2m"],
        is_local=True,
        rope_scaling={"type": "yarn", "factor": 16.0},  # 128k * 16 = ~2M
    ),
    # gpt-oss-120b: Removed - too large for 24GB RAM (kept for reference)
    # gpt-oss-120b would need ~120GB VRAM - skip for current hardware
    
    # ─── Specialized Models (Coding) ───
    # Qwen3-Coder: Strong for coding, good for large codebases
    ModelConfig(
        name="qwen3-coder-32b",
        provider="huggingface",
        model_id="Qwen/Qwen3-Coder-32B-Instruct",
        endpoint=os.getenv("HF_INFERENCE_URL"),
        api_key=os.getenv("HF_TOKEN"),
        context_window=128000,
        priority=15,
        size_billion=32.0,
        capabilities=["coding", "reasoning", "function-calling"],
        is_local=False,
    ),
    ModelConfig(
        name="qwen3-coder-7b",
        provider="local",
        model_id="Qwen/Qwen3-Coder-7B-Instruct",
        endpoint="",
        context_window=32768,
        quantization="q4_k_m",
        priority=20,
        size_billion=7.0,
        capabilities=["coding", "reasoning", "function-calling"],
        is_local=True,
    ),
    ModelConfig(
        name="deepseek-r1-local",
        provider="local",
        model_id="deepseek-ai/DeepSeek-R1-0528",
        endpoint="",
        context_window=131072,
        quantization="q4_k_m",
        priority=18,
        size_billion=70.0,
        capabilities=["reasoning", "coding", "math"],
        is_local=True,
    ),
    ModelConfig(
        name="llama3.3-coder-8b",
        provider="local",
        model_id="meta-llama/Llama-3.3-8B-Instruct",
        endpoint="",
        context_window=32768,
        quantization="q4_k_m",
        priority=22,
        size_billion=8.0,
        capabilities=["coding", "reasoning"],
        is_local=True,
    ),
    
    # ─── Specialized Models (Content Writing) ───
    ModelConfig(
        name="qwen3-7b-content",
        provider="local",
        model_id="Qwen/Qwen3-7B",
        endpoint="",
        context_window=32768,
        quantization="q4_k_m",
        priority=25,
        size_billion=7.0,
        capabilities=["content", "writing", "creative"],
        is_local=True,
    ),
    ModelConfig(
        name="qwen3-4b-content",
        provider="local",
        model_id="Qwen/Qwen3-4B",
        endpoint="",
        context_window=16384,
        quantization="q4_k_m",
        priority=30,
        size_billion=4.0,
        capabilities=["content", "writing", "fast"],
        is_local=True,
    ),
    ModelConfig(
        name="hermes-content",
        provider="local",
        model_id="NousResearch/Hermes-3-Llama-3.1-8B",
        endpoint="",
        context_window=32768,
        quantization="q4_k_m",
        priority=28,
        size_billion=8.0,
        capabilities=["content", "instruction-following"],
        is_local=True,
    ),
    
    # ─── Specialized Models (Image Generation) ───
    ModelConfig(
        name="sdxl-base-1.0",
        provider="local",
        model_id="stabilityai/stable-diffusion-xl-base-1.0",
        endpoint="",
        context_window=1,
        quantization="",
        priority=35,
        size_billion=0.0,
        capabilities=["image-generation", "high-quality"],
        is_local=True,
    ),
    ModelConfig(
        name="dreamshaper-8",
        provider="local",
        model_id="dreamshaper/dreamshaper-8",
        endpoint="",
        context_window=1,
        quantization="",
        priority=40,
        size_billion=0.0,
        capabilities=["image-generation", "lightweight"],
        is_local=True,
    ),
    ModelConfig(
        name="realistic-vision-5.1",
        provider="local",
        model_id="SGStyler/Realistic_Vision_V5.1",
        endpoint="",
        context_window=1,
        quantization="",
        priority=38,
        size_billion=0.0,
        capabilities=["image-generation", "photography", "product"],
        is_local=True,
    ),
    ModelConfig(
        name="anything-5",
        provider="local",
        model_id="stablediffusionapi/anything-v5",
        endpoint="",
        context_window=1,
        quantization="",
        priority=42,
        size_billion=0.0,
        capabilities=["image-generation", "anime"],
        is_local=True,
    ),
    
    # ─── Specialized Models (Video Generation) ───
    ModelConfig(
        name="wan-2.1",
        provider="local",
        model_id="Wan-AI/Wan2.1-T2V-14B",
        endpoint="",
        context_window=1,
        quantization="q4_k_m",
        priority=45,
        size_billion=14.0,
        capabilities=["video-generation", "text-to-video"],
        is_local=True,
    ),
    ModelConfig(
        name="hunyuan-video",
        provider="local",
        model_id="Tencent/HunyuanVideo",
        endpoint="",
        context_window=1,
        quantization="q4_k_m",
        priority=48,
        size_billion=13.0,
        capabilities=["video-generation", "high-quality"],
        is_local=True,
    ),
    ModelConfig(
        name="ltx-video",
        provider="local",
        model_id="Lightricks/LTX-Video",
        endpoint="",
        context_window=1,
        quantization="q4_k_m",
        priority=50,
        size_billion=12.0,
        capabilities=["video-generation", "short-clips"],
        is_local=True,
    ),
    
    # ─── Cloud Fallbacks ───
    ModelConfig(
        name="gpt-4o",
        provider="openai",
        model_id="gpt-4o",
        endpoint="https://api.openai.com/v1",
        api_key=os.getenv("OPENAI_API_KEY"),
        cost_per_1k_input=0.0025,  # gpt-4o: $2.50 / 1M input tokens
        cost_per_1k_output=0.01,   # gpt-4o: $10.00 / 1M output tokens
        priority=50,
        size_billion=200.0,  # Estimated
        capabilities=["reasoning", "multilingual", "coding", "vision", "long-context"],
        is_local=False,
    ),
    ModelConfig(
        name="claude-3-5-sonnet",
        provider="anthropic",
        model_id="claude-3-5-sonnet-20241022",
        endpoint="https://api.anthropic.com/v1",
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        cost_per_1k_input=0.003,
        cost_per_1k_output=0.015,
        priority=60,
        size_billion=175.0,
        capabilities=["reasoning", "multilingual", "coding", "long-context", "vision"],
        is_local=False,
    ),
    ModelConfig(
        name="openrouter-qwen-72b",
        provider="openrouter",
        model_id="qwen/qwen-2.5-72b-instruct",
        endpoint=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        api_key=os.getenv("OPENROUTER_API_KEY"),
        cost_per_1k_input=0.00035,  # ~$0.35 / 1M input (OpenRouter avg)
        cost_per_1k_output=0.0004,  # ~$0.40 / 1M output
        priority=70,
        size_billion=72.0,
        capabilities=["reasoning", "multilingual", "coding", "math", "long-context"],
        is_local=False,
    ),
    ModelConfig(
        name="openrouter-deepseek-r1",
        provider="openrouter",
        model_id="deepseek/deepseek-r1",
        endpoint=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        api_key=os.getenv("OPENROUTER_API_KEY"),
        cost_per_1k_input=0.00055,  # $0.55 / 1M input
        cost_per_1k_output=0.00219, # $2.19 / 1M output
        priority=71,
        size_billion=70.0,
        capabilities=["reasoning", "coding", "math"],
        is_local=False,
    ),
    ModelConfig(
        name="openrouter-auto",
        provider="openrouter",
        model_id="openrouter/auto",
        endpoint=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        api_key=os.getenv("OPENROUTER_API_KEY"),
        cost_per_1k_input=0.001,
        cost_per_1k_output=0.003,
        priority=75,
        capabilities=["reasoning", "multilingual", "coding"],
        is_local=False,
    ),
]


# ═══════════════════════════════════════════════════════════════
# Route Decision
# ═══════════════════════════════════════════════════════════════

@dataclass
class RouteDecision:
    model: str
    provider: str
    confidence: float
    explanation: str
    fallback_chain: List[str] = field(default_factory=list)
    estimated_cost: float = 0.0
    latency_ms: int = 0
    capabilities: List[str] = field(default_factory=list)
    size_billion: float = 0.0


# ═══════════════════════════════════════════════════════════════
# LLM Router — Enhanced with Hugging Face + Large Models
# ═══════════════════════════════════════════════════════════════

class LLMRouter:
    """
    Unified LLM Router with cascading fallback logic.
    
    Features:
    - Large model support (70B+ with quantization)
    - Hugging Face Inference API integration
    - Hugging Face local model support (transformers)
    - Intent-based routing
    - Health checking with caching
    - Cost tracking
    - Streaming support
    - Batch processing
    - Mixture-of-Agents (MoA)
    """
    
    def __init__(self, models: Optional[List[ModelConfig]] = None):
        self.models = {m.name: m for m in (models or DEFAULT_MODELS)}
        self.http = httpx.AsyncClient(timeout=120.0)
        self._health_cache: Dict[str, bool] = {}
        self._health_cache_time: Dict[str, float] = {}
        # Real cost tracker — persisted to COST_TRACKING_PATH (JSON),
        # accumulates per model/provider across calls and restarts.
        self._costs = get_cost_tracker() if get_cost_tracker else None
        self._hf_local_cache: Dict[str, Any] = {}  # Cache for local HF models
        
    # ───────────────────────────────────────────────────────────
    # Health Checks
    # ───────────────────────────────────────────────────────────
    
    async def _check_ollama_health(self, model: ModelConfig) -> bool:
        """Check if Ollama model is loaded and responsive."""
        try:
            resp = await self.http.get(
                f"{model.endpoint}/api/tags",
                timeout=5.0
            )
            if resp.status_code != 200:
                return False
            data = resp.json()
            models = [m["name"] for m in data.get("models", [])]
            return model.model_id in models or model.model_id.split(":")[0] in models
        except Exception as e:
            logger.warning(f"Ollama health check failed for {model.name}: {e}")
            return False
    
    async def _check_hf_health(self, model: ModelConfig) -> bool:
        """Check Hugging Face model availability."""
        if not self._valid_api_key(model.api_key):
            return False
        try:
            resp = await self.http.post(
                f"{model.endpoint}/{model.model_id}",
                headers={"Authorization": f"Bearer {model.api_key}"},
                json={"inputs": "test"},
                timeout=10.0,
            )
            # 200 = ready, 503 = loading (still valid)
            return resp.status_code in (200, 503)
        except Exception:
            return False
    
    async def _check_openai_health(self, model: ModelConfig) -> bool:
        """Check OpenAI API key validity."""
        if not model.api_key:
            return False
        try:
            resp = await self.http.get(
                "https://api.openai.com/v1/models",
                headers={"Authorization": f"Bearer {model.api_key}"},
                timeout=5.0
            )
            return resp.status_code == 200
        except Exception:
            return False

    async def _check_openrouter_health(self, model: ModelConfig) -> bool:
        """Validate both the OpenRouter key and configured model slug."""
        if not self._valid_api_key(model.api_key):
            return False
        if model.model_id == "openrouter/auto":
            return True
        try:
            resp = await self.http.get(
                f"{model.endpoint}/models",
                headers={"Authorization": f"Bearer {model.api_key}"},
                timeout=10.0,
            )
            if resp.status_code != 200:
                return False
            return any(item.get("id") == model.model_id for item in resp.json().get("data", []))
        except Exception:
            return False

    async def _check_vllm_health(self, model: ModelConfig) -> bool:
        """Check vLLM server health by querying its /v1/models endpoint."""
        try:
            resp = await self.http.get(
                f"{model.endpoint}/v1/models",
                timeout=5.0,
            )
            if resp.status_code != 200:
                return False
            models = resp.json().get("data", [])
            return any(model.model_id in (m.get("id") or "") for m in models)
        except Exception:
            return False

    @staticmethod
    def _valid_api_key(api_key: Optional[str]) -> bool:
        key = (api_key or "").strip().lower()
        return (
            len(key) > 10
            and "your-" not in key
            and "change-me" not in key
            and not key.endswith("...")
        )
    
    async def _check_health(self, model: ModelConfig) -> bool:
        """Generic health check with caching (30s TTL)."""
        cache_key = model.name
        now = time.time()
        
        # Check cache (30s TTL)
        if cache_key in self._health_cache:
            cache_age = now - self._health_cache_time.get(cache_key, 0)
            if cache_age < 30:
                return self._health_cache[cache_key]
        
        if model.provider == "ollama":
            healthy = await self._check_ollama_health(model)
        elif model.provider == "huggingface":
            healthy = await self._check_hf_health(model)
        elif model.provider == "openai":
            healthy = await self._check_openai_health(model)
        elif model.provider == "openrouter":
            healthy = await self._check_openrouter_health(model)
        elif model.provider == "anthropic":
            healthy = self._valid_api_key(model.api_key)
        elif model.provider == "groq":
            healthy = self._valid_api_key(model.api_key)  # Groq uses OpenAI-compatible API
        elif model.provider == "vllm":
            healthy = await self._check_vllm_health(model)
        elif model.provider == "local":
            healthy = True  # Local models always healthy if files exist
        else:
            healthy = False
        
        self._health_cache[cache_key] = healthy
        self._health_cache_time[cache_key] = now
        return healthy
    
    # ───────────────────────────────────────────────────────────
    # Routing Logic — Enhanced with capability matching
    # ───────────────────────────────────────────────────────────
    
    def _detect_intent(self, prompt: str) -> Dict[str, Any]:
        """
        Advanced intent detection for routing.
        Matches task to model capabilities.
        """
        prompt_lower = prompt.lower()
        
        # Coding tasks → DeepSeek Coder (large)
        if any(k in prompt_lower for k in ["code", "program", "bug", "fix", "api", "function", "class", "debug", "python", "javascript", "typescript", "golang", "rust", "java", "c++", "sql"]):
            return {
                "intent": "coding",
                "recommended": "deepseek-coder-33b",
                "confidence": 0.9,
                "required_capabilities": ["coding"],
            }
        
        # Math / reasoning → DeepSeek R1 (70B)
        if any(k in prompt_lower for k in ["math", "calculate", "equation", "proof", "theorem", "solve", "logic", "reason", "deduce", "infer"]):
            return {
                "intent": "reasoning",
                "recommended": "deepseek-r1-70b",
                "confidence": 0.88,
                "required_capabilities": ["reasoning", "math"],
            }
        
        # Research / analysis → Qwen 72B (large context)
        if any(k in prompt_lower for k in ["research", "analyze", "compare", "study", "report", "investigate", "trend", "summarize", "document"]):
            return {
                "intent": "research",
                "recommended": "qwen2.5-72b",
                "confidence": 0.85,
                "required_capabilities": ["reasoning", "long-context"],
            }
        
        # Creative writing → Llama 3.3 70B or Qwen
        if any(k in prompt_lower for k in ["write", "create", "story", "script", "blog", "content", "post", "novel", "poem", "essay"]):
            return {
                "intent": "creative",
                "recommended": "llama3.3-70b",
                "confidence": 0.8,
                "required_capabilities": ["reasoning", "multilingual"],
            }
        
        # Multilingual → Qwen (best multilingual)
        if any(k in prompt_lower for k in ["dịch", "translate", "vietnamese", "english", "chinese", "japanese", "korean", "french", "german", "spanish"]):
            return {
                "intent": "multilingual",
                "recommended": "qwen2.5-72b",
                "confidence": 0.85,
                "required_capabilities": ["multilingual"],
            }
        
        # Long context → Qwen 72B (131K context)
        if len(prompt) > 5000:
            return {
                "intent": "long-context",
                "recommended": "qwen2.5-72b",
                "confidence": 0.9,
                "required_capabilities": ["long-context"],
            }
        
        # Short / quick tasks → smaller model
        if len(prompt) < 200:
            return {
                "intent": "quick",
                "recommended": "deepseek-coder-8b",
                "confidence": 0.6,
                "required_capabilities": [],
            }
        
        # Default → Qwen 72B (best general purpose)
        return {
            "intent": "general",
            "recommended": "qwen2.5-72b",
            "confidence": 0.5,
            "required_capabilities": ["reasoning"],
        }
    
    def _has_capabilities(self, model: ModelConfig, required: List[str]) -> bool:
        """Check if model has all required capabilities."""
        if not required:
            return True
        return all(cap in model.capabilities for cap in required)
    
    async def route(
        self,
        prompt: str,
        preferred_model: Optional[str] = None,
        required_capabilities: Optional[List[str]] = None,
        max_cost: Optional[float] = None,
        prefer_local: bool = True,
    ) -> RouteDecision:
        """
        Route request to best available model with fallback chain.
        
        Algorithm:
        1. Rule-based: Use preferred model if specified
        2. Intent-based: Match task to model capability
        3. Health-based: Filter out unhealthy models
        4. Cost-based: Prefer free (local) models
        5. Fallback chain: Build ordered list of alternatives
        """
        start = time.time()
        
        # Step 1: Rule-based (preferred model)
        if preferred_model and preferred_model in self.models:
            model = self.models[preferred_model]
            if await self._check_health(model):
                latency = int((time.time() - start) * 1000)
                return RouteDecision(
                    model=model.name,
                    provider=model.provider,
                    confidence=1.0,
                    explanation=f"Rule: user preferred {model.name}",
                    fallback_chain=[m.name for m in self._get_fallback_chain(model)],
                    estimated_cost=0.0 if model.is_local else 0.001,
                    latency_ms=latency,
                    capabilities=model.capabilities,
                    size_billion=model.size_billion,
                )
        
        # Step 2: Intent-based routing
        intent = self._detect_intent(prompt)
        recommended = intent.get("recommended", "qwen2.5-72b")
        required_caps = required_capabilities or intent.get("required_capabilities", [])
        
        # Step 3: Build candidate pool (healthy + enabled + capable)
        candidates = []
        for name, model in self.models.items():
            if not model.enabled:
                continue
            if not self._has_capabilities(model, required_caps):
                continue
            if max_cost and not model.is_local and model.cost_per_1k_input > max_cost:
                continue
            if prefer_local and not model.is_local:
                # Still include cloud as fallback, but lower priority
                pass
            if await self._check_health(model):
                candidates.append(model)
        
        # Sort: local first, then by priority
        candidates.sort(key=lambda m: (not m.is_local, m.priority))
        
        # Step 4: Find best match
        primary = None
        fallback_chain = []
        
        for candidate in candidates:
            if candidate.name == recommended:
                primary = candidate
            else:
                fallback_chain.append(candidate.name)
        
        if not primary and candidates:
            primary = candidates[0]
            fallback_chain = [c.name for c in candidates[1:]]
        
        if not primary:
            raise RuntimeError("No healthy LLM available")
        
        latency = int((time.time() - start) * 1000)
        
        return RouteDecision(
            model=primary.name,
            provider=primary.provider,
            confidence=intent.get("confidence", 0.5),
            explanation=f"Intent: {intent['intent']} → {primary.name} ({primary.size_billion}B, priority={primary.priority})",
            fallback_chain=fallback_chain[:5],
            estimated_cost=0.0 if primary.is_local else 0.001,
            latency_ms=latency,
            capabilities=primary.capabilities,
            size_billion=primary.size_billion,
        )
    
    def _get_fallback_chain(self, primary: ModelConfig) -> List[ModelConfig]:
        """Build fallback chain for a primary model."""
        all_models = sorted(self.models.values(), key=lambda m: (not m.is_local, m.priority))
        return [m for m in all_models if m.name != primary.name and m.enabled][:5]

    # ───────────────────────────────────────────────────────────
    # Cost Tracking — real USD cost per call, persisted
    # ───────────────────────────────────────────────────────────

    def _track_cost(self, model: ModelConfig, prompt_tokens: int, completion_tokens: int) -> float:
        """
        Compute real USD cost from token usage × model pricing, and record
        into the shared CostTracker (JSON-persisted, survives restarts).
        Local models price at $0 but token usage is still tracked.
        """
        cost = (prompt_tokens / 1000.0 * model.cost_per_1k_input
                + completion_tokens / 1000.0 * model.cost_per_1k_output)
        if self._costs is not None:
            try:
                self._costs.record(
                    model=model.name,
                    provider=model.provider,
                    input_tokens=prompt_tokens,
                    output_tokens=completion_tokens,
                    cost_usd=cost,
                )
            except Exception as e:
                logger.debug(f"Cost tracking failed for {model.name}: {e}")
        return round(cost, 8)
    
    # ───────────────────────────────────────────────────────────
    # Generation — Enhanced with streaming + all providers
    # ───────────────────────────────────────────────────────────
    
    async def generate(
        self,
        prompt: str,
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate text using routed model with fallback."""
        decision = await self.route(prompt, model)
        model_config = self.models[decision.model]
        
        # Try primary model
        try:
            result = await self._generate_with_model(
                model_config, prompt, system_prompt, temperature, max_tokens, stream, **kwargs
            )
            result["route"] = {
                "model": decision.model,
                "provider": decision.provider,
                "confidence": decision.confidence,
                "latency_ms": decision.latency_ms,
                "size_billion": decision.size_billion,
                "capabilities": decision.capabilities,
            }
            return result
        except Exception as e:
            logger.warning(f"Primary model {decision.model} failed: {e}")
            
            # Fallback chain
            for fallback_name in decision.fallback_chain:
                try:
                    fallback_config = self.models[fallback_name]
                    logger.info(f"Trying fallback: {fallback_name}")
                    result = await self._generate_with_model(
                        fallback_config, prompt, system_prompt, temperature, max_tokens, stream, **kwargs
                    )
                    result["route"] = {
                        "model": fallback_name,
                        "provider": fallback_config.provider,
                        "confidence": 0.5,
                        "fallback_from": decision.model,
                        "size_billion": fallback_config.size_billion,
                    }
                    return result
                except Exception as e2:
                    logger.warning(f"Fallback {fallback_name} failed: {e2}")
                    continue
            
            raise RuntimeError("All models failed")
    
    async def _generate_with_model(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate with specific model."""
        
        if model.provider == "ollama":
            return await self._generate_ollama(model, prompt, system_prompt, temperature, max_tokens, stream, **kwargs)
        elif model.provider == "huggingface":
            return await self._generate_hf(model, prompt, system_prompt, temperature, max_tokens, **kwargs)
        elif model.provider == "openai":
            return await self._generate_openai(model, prompt, system_prompt, temperature, max_tokens)
        elif model.provider == "anthropic":
            return await self._generate_anthropic(model, prompt, system_prompt, temperature, max_tokens)
        elif model.provider == "openrouter":
            return await self._generate_openrouter(model, prompt, system_prompt, temperature, max_tokens)
        elif model.provider == "groq":
            return await self._generate_openai(model, prompt, system_prompt, temperature, max_tokens)  # Groq uses OpenAI-compatible API
        elif model.provider == "vllm":
            return await self._generate_vllm(model, prompt, system_prompt, temperature, max_tokens)
        elif model.provider == "local":
            return await self._generate_hf_local(model, prompt, system_prompt, max_tokens=max_tokens, temperature=temperature, **kwargs)
        else:
            raise ValueError(f"Unknown provider: {model.provider}")
    
    async def _generate_ollama(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate using Ollama API with GPU offloading support."""
        payload = {
            "model": model.model_id,
            "prompt": prompt,
            "stream": stream,
            "options": {
                "temperature": temperature or model.temperature,
                "num_predict": max_tokens or model.max_tokens,
            }
        }
        if system_prompt:
            payload["system"] = system_prompt
        
        # GPU offloading for large models
        if model.gpu_layers:
            payload["options"]["num_gpu"] = model.gpu_layers
        
        # Quantization
        if model.quantization:
            payload["options"]["quantization"] = model.quantization
        
        # Additional kwargs
        for k, v in kwargs.items():
            payload["options"][k] = v
        
        if stream:
            return await self._stream_ollama(model, payload)
        
        resp = await self.http.post(
            f"{model.endpoint}/api/generate",
            json=payload,
            timeout=300.0  # 5 min for large models
        )
        resp.raise_for_status()
        data = resp.json()

        prompt_tokens = data.get("prompt_eval_count", 0)
        completion_tokens = data.get("eval_count", 0)
        cost = self._track_cost(model, prompt_tokens, completion_tokens)

        return {
            "text": data.get("response", ""),
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
            "model": model.name,
            "provider": "ollama",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    async def _stream_ollama(self, model: ModelConfig, payload: Dict) -> AsyncIterator[str]:
        """Stream response from Ollama."""
        async with self.http.stream(
            "POST",
            f"{model.endpoint}/api/generate",
            json=payload,
            timeout=300.0,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if line:
                    data = json.loads(line)
                    if data.get("response"):
                        yield data["response"]
    
    # Local Hugging Face inference (no API key required)
    HF_TRANSFORMERS_AVAILABLE = False
    _hf_pipeline = None
    _hf_model = None
    _hf_tokenizer = None
    
    def _init_hf_local(self, model_config: ModelConfig = None):
        """Initialize local Hugging Face model for GPT-OSS with optional RoPE scaling for 2M context."""
        global HF_TRANSFORMERS_AVAILABLE, _hf_pipeline, _hf_model, _hf_tokenizer
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline, LlamaForCausalLM
            HF_TRANSFORMERS_AVAILABLE = True
            model_path = os.getenv("HF_LOCAL_MODEL_PATH", "./models/gpt-oss-20b")
            if os.path.exists(model_path):
                logger.info(f"Loading local HF model from {model_path}")
                
                # Build model loading kwargs
                model_kwargs = {
                    "torch_dtype": torch.float16,
                    "device_map": "auto",
                    "load_in_4bit": True,  # 4-bit quantization for 24GB RAM
                }
                
                # Support for 2M context with RoPE scaling (YaRN)
                if model_config and model_config.rope_scaling:
                    model_kwargs["rope_scaling"] = model_config.rope_scaling
                    # Increase max position embeddings for extended context
                    original_ctx = 131072  # GPT-OSS base context
                    target_ctx = model_config.context_window
                    scaling_factor = target_ctx / original_ctx
                    logger.info(f"Using RoPE scaling with factor {scaling_factor} for {target_ctx} context")
                
                _hf_tokenizer = AutoTokenizer.from_pretrained(model_path)
                _hf_model = AutoModelForCausalLM.from_pretrained(
                    model_path,
                    **model_kwargs,
                )
                _hf_pipeline = pipeline(
                    "text-generation",
                    model=_hf_model,
                    tokenizer=_hf_tokenizer,
                )
        except ImportError as e:
            logger.debug(f"HF local not available: {e}")
            HF_TRANSFORMERS_AVAILABLE = False
    
    async def _generate_hf_local(self, model: ModelConfig, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        """Generate using local Hugging Face model (no API key)."""
        loop = asyncio.get_event_loop()
        
        def _sync_generate():
            if not HF_TRANSFORMERS_AVAILABLE or self._hf_pipeline is None:
                raise ValueError("Local HF model not initialized. Run _init_hf_local() first.")
            
            full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
            result = self._hf_pipeline(
                full_prompt,
                max_new_tokens=kwargs.get("max_tokens", 1024),
                temperature=kwargs.get("temperature", 0.7),
                top_p=kwargs.get("top_p", 0.9),
                do_sample=True,
            )
            return result[0]["generated_text"]
        
        text = await loop.run_in_executor(None, _sync_generate)
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        cost = self._track_cost(model, estimate_tokens(full_prompt), estimate_tokens(text))
        return {
            "text": text,
            "model": model.name,
            "provider": "huggingface-local",
            "cost": cost,
            "size_billion": model.size_billion,
        }

    async def _generate_hf(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Generate using Hugging Face Inference API."""
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        
        payload = {
            "inputs": full_prompt,
            "parameters": {
                "temperature": temperature or model.temperature,
                "max_new_tokens": max_tokens or model.max_tokens,
                "return_full_text": False,
                "do_sample": True,
            }
        }
        
        # Add optional parameters
        if "top_p" in kwargs:
            payload["parameters"]["top_p"] = kwargs["top_p"]
        if "top_k" in kwargs:
            payload["parameters"]["top_k"] = kwargs["top_k"]
        
        resp = await self.http.post(
            f"{model.endpoint}/{model.model_id}",
            headers={
                "Authorization": f"Bearer {model.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=120.0,
        )
        
        if resp.status_code == 503:
            # Model is loading, wait and retry
            logger.info(f"HF model {model.model_id} is loading, waiting...")
            await asyncio.sleep(20)
            resp = await self.http.post(
                f"{model.endpoint}/{model.model_id}",
                headers={"Authorization": f"Bearer {model.api_key}"},
                json=payload,
                timeout=120.0,
            )
        
        resp.raise_for_status()
        data = resp.json()
        
        # HF returns list of dicts
        if isinstance(data, list) and data:
            text = data[0].get("generated_text", "")
        else:
            text = str(data)
        
        cost = self._track_cost(model, estimate_tokens(full_prompt), estimate_tokens(text))
        return {
            "text": text,
            "usage": {"total_tokens": 0},  # HF doesn't return usage (estimated in cost tracker)
            "model": model.name,
            "provider": "huggingface",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    async def _generate_openai(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate using OpenAI API."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        resp = await self.http.post(
            f"{model.endpoint}/chat/completions",
            headers={"Authorization": f"Bearer {model.api_key}"},
            json={
                "model": model.model_id,
                "messages": messages,
                "temperature": temperature or model.temperature,
                "max_tokens": max_tokens or model.max_tokens,
            },
            timeout=60.0
        )
        resp.raise_for_status()
        data = resp.json()
        
        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens", 0)
        output_tokens = usage.get("completion_tokens", 0)
        cost = self._track_cost(model, input_tokens, output_tokens)

        return {
            "text": data["choices"][0]["message"]["content"],
            "usage": usage,
            "model": model.name,
            "provider": "openai",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    async def _generate_anthropic(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate using Anthropic API."""
        resp = await self.http.post(
            f"{model.endpoint}/messages",
            headers={
                "x-api-key": model.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json={
                "model": model.model_id,
                "max_tokens": max_tokens or model.max_tokens,
                "temperature": temperature or model.temperature,
                "system": system_prompt or "",
                "messages": [{"role": "user", "content": prompt}]
            },
            timeout=60.0
        )
        resp.raise_for_status()
        data = resp.json()

        usage = data.get("usage", {})
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        cost = self._track_cost(model, input_tokens, output_tokens)

        return {
            "text": data["content"][0]["text"],
            "usage": usage,
            "model": model.name,
            "provider": "anthropic",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    async def _generate_openrouter(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate using OpenRouter API."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        resp = await self.http.post(
            f"{model.endpoint}/chat/completions",
            headers={"Authorization": f"Bearer {model.api_key}"},
            json={
                "model": model.model_id,
                "messages": messages,
                "temperature": temperature or model.temperature,
                "max_tokens": max_tokens or model.max_tokens,
            },
            timeout=60.0
        )
        resp.raise_for_status()
        data = resp.json()

        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens", 0)
        output_tokens = usage.get("completion_tokens", 0)
        cost = self._track_cost(model, input_tokens, output_tokens)

        return {
            "text": data["choices"][0]["message"]["content"],
            "usage": usage,
            "model": model.name,
            "provider": "openrouter",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    async def _generate_vllm(
        self,
        model: ModelConfig,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """Generate using vLLM OpenAI-compatible API."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        resp = await self.http.post(
            f"{model.endpoint}/v1/chat/completions",
            json={
                "model": model.model_id,
                "messages": messages,
                "temperature": temperature or model.temperature,
                "max_tokens": max_tokens or model.max_tokens,
            },
            timeout=300.0
        )
        resp.raise_for_status()
        data = resp.json()

        usage = data.get("usage", {})
        cost = self._track_cost(
            model,
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
        )

        return {
            "text": data["choices"][0]["message"]["content"],
            "usage": usage,
            "model": model.name,
            "provider": "vllm",
            "cost": cost,
            "size_billion": model.size_billion,
        }
    
    # ───────────────────────────────────────────────────────────
    # Batch Processing — Process multiple prompts in parallel
    # ───────────────────────────────────────────────────────────
    
    async def batch_generate(
        self,
        prompts: List[str],
        system_prompt: Optional[str] = None,
        max_concurrent: int = 5,
    ) -> List[Dict[str, Any]]:
        """Process multiple prompts in parallel."""
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def run_one(prompt: str) -> Dict[str, Any]:
            async with semaphore:
                try:
                    return await self.generate(prompt, system_prompt=system_prompt)
                except Exception as e:
                    return {"error": str(e), "prompt": prompt}
        
        return await asyncio.gather(*[run_one(p) for p in prompts])
    
    # ───────────────────────────────────────────────────────────
    # Mixture-of-Agents (from Hermes)
    # ───────────────────────────────────────────────────────────
    
    async def generate_moa(
        self,
        prompt: str,
        reference_models: List[str] = None,
        aggregator_model: str = "qwen2.5-72b",
        system_prompt: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Mixture-of-Agents: Generate with multiple models, then aggregate.
        Uses large models for better quality.
        """
        if reference_models is None:
            reference_models = ["deepseek-coder-33b", "llama3.3-70b", "qwen2.5-72b"]
        
        # Run reference models in parallel
        async def run_ref(model_name: str) -> Dict[str, Any]:
            try:
                return await self.generate(prompt, model=model_name, system_prompt=system_prompt)
            except Exception as e:
                return {"error": str(e), "model": model_name}
        
        ref_results = await asyncio.gather(*[run_ref(m) for m in reference_models])
        
        # Build advisory context
        advisory = []
        for r in ref_results:
            if "error" in r:
                continue
            advisory.append(f"--- {r['model']} ({r.get('size_billion', 0)}B) ---\n{r['text']}\n")
        
        # Aggregate with primary model
        aggregate_prompt = f"""Original prompt: {prompt}

Reference model outputs:
{"".join(advisory)}

Synthesize the best answer from all references. Be concise but comprehensive.
Focus on accuracy and completeness."""
        
        return await self.generate(aggregate_prompt, model=aggregator_model, system_prompt=system_prompt)
    
    # ───────────────────────────────────────────────────────────
    # Model Management — List, pull, info
    # ───────────────────────────────────────────────────────────
    
    async def list_available_models(self) -> List[Dict[str, Any]]:
        """List all available models with health status."""
        models_info = []
        for name, model in self.models.items():
            healthy = await self._check_health(model)
            models_info.append({
                "name": name,
                "provider": model.provider,
                "model_id": model.model_id,
                "size_billion": model.size_billion,
                "capabilities": model.capabilities,
                "is_local": model.is_local,
                "healthy": healthy,
                "priority": model.priority,
                "quantization": model.quantization,
                "context_window": model.context_window,
            })
        return models_info
    
    async def pull_ollama_model(self, model_name: str) -> Dict[str, Any]:
        """Pull an Ollama model."""
        model = self.models.get(model_name)
        if not model or model.provider != "ollama":
            return {"error": f"Model {model_name} not found or not an Ollama model"}
        
        try:
            resp = await self.http.post(
                f"{model.endpoint}/api/pull",
                json={"name": model.model_id},
                timeout=600.0,  # 10 min for large models
            )
            resp.raise_for_status()
            return {"status": "success", "model": model_name, "model_id": model.model_id}
        except Exception as e:
            return {"error": str(e)}
    
    # ───────────────────────────────────────────────────────────
    # Cost Tracking
    # ───────────────────────────────────────────────────────────
    
    def get_cost_summary(self) -> Dict[str, Any]:
        """
        Return real accumulated cost summary.

        Includes: total USD, calls, tokens, breakdown per model/provider,
        pricing table, and recent calls. Persisted across restarts at
        COST_TRACKING_PATH (default .data/llm_costs.json).
        """
        if self._costs is not None:
            return self._costs.summary()
        return {"total_cost_usd": 0.0, "total_calls": 0, "note": "cost tracker unavailable"}
    
    async def close(self):
        await self.http.aclose()


# ═══════════════════════════════════════════════════════════════
# FastAPI Gateway — Unified API for all LLM providers
# ═══════════════════════════════════════════════════════════════

def create_app():
    """Create FastAPI app for LLM Router."""
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import StreamingResponse
    from pydantic import BaseModel
    
    app = FastAPI(title="LLM Router", description="Unified LLM API Gateway")
    router = LLMRouter()
    
    class GenerateRequest(BaseModel):
        prompt: str
        model: Optional[str] = None
        system_prompt: Optional[str] = None
        temperature: Optional[float] = None
        max_tokens: Optional[int] = None
        stream: bool = False
        required_capabilities: Optional[List[str]] = None
        max_cost: Optional[float] = None
        prefer_local: bool = True
    
    class BatchRequest(BaseModel):
        prompts: List[str]
        system_prompt: Optional[str] = None
        max_concurrent: int = 5
    
    class MoARequest(BaseModel):
        prompt: str
        reference_models: Optional[List[str]] = None
        aggregator_model: str = "qwen2.5-72b"
        system_prompt: Optional[str] = None
    
    @app.get("/health")
    async def health():
        return {"status": "ok"}
    
    @app.get("/models")
    async def list_models():
        return await router.list_available_models()
    
    @app.post("/generate")
    async def generate(req: GenerateRequest):
        try:
            if req.stream:
                # Streaming response
                async def stream_gen():
                    result = await router.generate(
                        prompt=req.prompt,
                        model=req.model,
                        system_prompt=req.system_prompt,
                        temperature=req.temperature,
                        max_tokens=req.max_tokens,
                        stream=True,
                    )
                    yield json.dumps(result)
                return StreamingResponse(stream_gen(), media_type="application/json")
            
            result = await router.generate(
                prompt=req.prompt,
                model=req.model,
                system_prompt=req.system_prompt,
                temperature=req.temperature,
                max_tokens=req.max_tokens,
                required_capabilities=req.required_capabilities,
                max_cost=req.max_cost,
                prefer_local=req.prefer_local,
            )
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/batch")
    async def batch_generate(req: BatchRequest):
        try:
            results = await router.batch_generate(
                req.prompts, req.system_prompt, req.max_concurrent
            )
            return {"results": results}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/moa")
    async def mixture_of_agents(req: MoARequest):
        try:
            result = await router.generate_moa(
                req.prompt, req.reference_models, req.aggregator_model, req.system_prompt
            )
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @app.post("/models/{model_name}/pull")
    async def pull_model(model_name: str):
        return await router.pull_ollama_model(model_name)
    
    @app.get("/route")
    async def get_route(prompt: str, model: Optional[str] = None):
        try:
            decision = await router.route(prompt, model)
            return {
                "model": decision.model,
                "provider": decision.provider,
                "confidence": decision.confidence,
                "explanation": decision.explanation,
                "fallback_chain": decision.fallback_chain,
                "estimated_cost": decision.estimated_cost,
                "size_billion": decision.size_billion,
                "capabilities": decision.capabilities,
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/cost")
    async def cost_summary():
        """Real accumulated LLM cost (per model/provider, persisted)."""
        return router.get_cost_summary()

    @app.post("/cost/reset")
    async def cost_reset():
        if router._costs is not None:
            router._costs.reset()
        return {"status": "reset"}

    return app


# ═══════════════════════════════════════════════════════════════
# CLI Usage
# ═══════════════════════════════════════════════════════════════

async def main():
    router = LLMRouter()
    
    print("🧠 Personal AI Platform — LLM Router")
    print(f"   Total models: {len(router.models)}")
    print(f"   Local models: {sum(1 for m in router.models.values() if m.is_local)}")
    print(f"   Cloud models: {sum(1 for m in router.models.values() if not m.is_local)}")
    print(f"   70B+ models: {sum(1 for m in router.models.values() if m.size_billion >= 70)}")
    print()
    
    # List all models
    print("📋 Available Models:")
    models = await router.list_available_models()
    for m in models:
        status = "✅" if m["healthy"] else "❌"
        local = "🏠" if m["is_local"] else "☁️"
        print(f"  {status} {local} {m['name']:30s} {m['size_billion']:6.1f}B  {m['provider']:12s}  {m['capabilities']}")
    print()
    
    # Test routing
    print("🧪 Testing routing:")
    test_prompts = [
        "Viết code Python để crawl dữ liệu",
        "Phân tích xu hướng thị trường crypto 2025",
        "Dịch bài viết từ tiếng Anh sang tiếng Việt",
        "Giải bài toán tích phân này: ∫x²dx",
    ]
    
    for prompt in test_prompts:
        decision = await router.route(prompt)
        print(f"  📝 '{prompt[:50]}...'")
        print(f"     → {decision.model} ({decision.size_billion}B, {decision.provider})")
        print(f"     Confidence: {decision.confidence:.0%} | {decision.explanation}")
        print()
    
    await router.close()

if __name__ == "__main__":
    asyncio.run(main())