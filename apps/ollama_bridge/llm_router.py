#!/usr/bin/env python3
"""
Unified LLM Router — Personal AI Platform
==========================================

Router này sẽ tự động chọn LLM phù hợp nhất dựa trên:
- Yêu cầu của agent (preferred_model)
- Độ phức tạp của task (ví dụ: code generation cần model mạnh hơn)
- Cost, latency, availability
- Fallback mechanism khi 1 model fail

Hỗ trợ:
- Ollama (local models: Qwen, DeepSeek, Llama, etc.)
- OpenAI (GPT-3.5, GPT-4)
- Anthropic (Claude)
- Google (Gemini)
"""

import asyncio
import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)


class LLMRouter:
    """
    Routes LLM calls to the best available model.
    """

    def __init__(self):
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        self.google_api_key = os.getenv("GOOGLE_API_KEY")

        self.available_models: Dict[str, Dict[str, Any]] = {}
        self.model_costs: Dict[str, float] = {
            # Cost per 1k tokens (approximate, for estimation)
            "qwen2.5:7b": 0.0005,
            "deepseek-coder:6.7b": 0.0005,
            "llama3:8b": 0.0005,
            "gpt-3.5-turbo": 0.0015,
            "gpt-4o": 0.005,
            "claude-3-opus-20240229": 0.015,
            "gemini-pro": 0.0005,
            "mock": 0.0,
        }
        self.model_latency: Dict[str, float] = {
            "qwen2.5:7b": 0.5,
            "deepseek-coder:6.7b": 0.5,
            "llama3:8b": 0.5,
            "gpt-3.5-turbo": 1.0,
            "gpt-4o": 2.0,
            "claude-3-opus-20240229": 3.0,
            "gemini-pro": 1.0,
            "mock": 0.01,
        }

        self.client = httpx.AsyncClient(timeout=60.0)
        asyncio.create_task(self._update_ollama_models())

    async def _update_ollama_models(self):
        """Fetch available Ollama models."""
        try:
            resp = await self.client.get(f"{self.ollama_base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            for model_info in data.get("models", []):
                name = model_info["name"]
                self.available_models[name] = {"type": "ollama", "name": name}
            logger.info(f"Found Ollama models: {list(self.available_models.keys())}")
        except httpx.RequestError as e:
            logger.warning(f"Could not connect to Ollama at {self.ollama_base_url}: {e}")
        except Exception as e:
            logger.warning(f"Error fetching Ollama models: {e}")

    def _get_model_priority(self, model_name: str) -> int:
        """Prioritize models: local > cloud, cheaper > expensive."""
        if model_name.startswith("qwen") or model_name.startswith("deepseek") or model_name.startswith("llama"):
            return 1  # Local, preferred
        if "gpt-3.5" in model_name:
            return 2
        if "gemini" in model_name:
            return 3
        if "gpt-4" in model_name:
            return 4
        if "claude" in model_name:
            return 5
        return 99

    def _select_model(self, preferred_model: Optional[str] = None) -> Tuple[str, str]:
        """
        Selects the best model based on preference and availability.
        Returns (model_name, model_type).
        """
        candidates = []

        # Add preferred model if specified and available
        if preferred_model:
            if preferred_model in self.available_models:
                candidates.append((preferred_model, self.available_models[preferred_model]["type"]))
            elif "gpt" in preferred_model and self.openai_api_key:
                candidates.append((preferred_model, "openai"))
            elif "claude" in preferred_model and self.anthropic_api_key:
                candidates.append((preferred_model, "anthropic"))
            elif "gemini" in preferred_model and self.google_api_key:
                candidates.append((preferred_model, "google"))

        # Add other available Ollama models
        for name, info in self.available_models.items():
            if info["type"] == "ollama":
                candidates.append((name, "ollama"))

        # Add cloud models if API keys are present
        if self.openai_api_key:
            candidates.append(("gpt-4o", "openai"))
            candidates.append(("gpt-3.5-turbo", "openai"))
        if self.anthropic_api_key:
            candidates.append(("claude-3-opus-20240229", "anthropic"))
        if self.google_api_key:
            candidates.append(("gemini-pro", "google"))

        # Sort candidates by priority
        candidates.sort(key=lambda x: self._get_model_priority(x[0]))

        if not candidates:
            raise ValueError("No LLM models available. Check your Ollama server and API keys.")

        return candidates[0]

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
    ) -> Dict[str, Any]:
        """
        Generates text using the selected LLM.
        """
        selected_model_name, selected_model_type = self._select_model(model)
        logger.info(f"Routing request to model: {selected_model_name} ({selected_model_type})")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        start_time = time.time()
        response_text = ""
        total_cost = 0.0

        try:
            if selected_model_type == "ollama":
                response_text, total_cost = await self._generate_ollama(
                    selected_model_name, messages, max_tokens, temperature, stream
                )
            elif selected_model_type == "openai":
                response_text, total_cost = await self._generate_openai(
                    selected_model_name, messages, max_tokens, temperature, stream
                )
            elif selected_model_type == "anthropic":
                response_text, total_cost = await self._generate_anthropic(
                    selected_model_name, messages, max_tokens, temperature, stream
                )
            elif selected_model_type == "google":
                response_text, total_cost = await self._generate_google(
                    selected_model_name, messages, max_tokens, temperature, stream
                )
            else:
                raise ValueError(f"Unsupported model type: {selected_model_type}")

            latency = time.time() - start_time
            logger.info(f"Model {selected_model_name} responded in {latency:.2f}s, cost: ${total_cost:.4f}")

            return {
                "text": response_text,
                "model": selected_model_name,
                "latency_sec": latency,
                "cost": total_cost,
                "success": True,
            }

        except Exception as e:
            logger.error(f"LLM generation failed for {selected_model_name}: {e}")
            return {
                "text": "",
                "model": selected_model_name,
                "latency_sec": time.time() - start_time,
                "cost": 0.0,
                "success": False,
                "error": str(e),
            }

    async def _generate_ollama(
        self, model_name: str, messages: List[Dict], max_tokens: int, temperature: float, stream: bool
    ) -> Tuple[str, float]:
        """Generate text using Ollama."""
        url = f"{self.ollama_base_url}/api/chat"
        payload = {
            "model": model_name,
            "messages": messages,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
            "stream": stream,
        }
        response_text = ""
        async with self.client.stream("POST", url, json=payload) as response:
            response.raise_for_status()
            async for chunk in response.aiter_bytes():
                try:
                    json_chunk = json.loads(chunk.decode("utf-8"))
                    if "content" in json_chunk["message"]:
                        response_text += json_chunk["message"]["content"]
                except json.JSONDecodeError:
                    pass # Handle incomplete JSON chunks if necessary
        
        # Simple token count for cost estimation
        input_tokens = sum(len(m["content"].split()) for m in messages)
        output_tokens = len(response_text.split())
        cost = (input_tokens + output_tokens) / 1000 * self.model_costs.get(model_name, 0.0005)
        return response_text, cost

    async def _generate_openai(
        self, model_name: str, messages: List[Dict], max_tokens: int, temperature: float, stream: bool
    ) -> Tuple[str, float]:
        """Generate text using OpenAI API."""
        if not self.openai_api_key:
            raise ValueError("OpenAI API key not set.")

        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.openai_api_key}"}
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": stream,
        }
        response = await self.client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        response_text = data["choices"][0]["message"]["content"]

        # Calculate cost based on usage
        usage = data.get("usage", {})
        input_tokens = usage.get("prompt_tokens", 0)
        output_tokens = usage.get("completion_tokens", 0)
        cost_per_1k_input = self.model_costs.get(f"{model_name}_input", self.model_costs.get(model_name, 0.0))
        cost_per_1k_output = self.model_costs.get(f"{model_name}_output", self.model_costs.get(model_name, 0.0))
        total_cost = (input_tokens / 1000 * cost_per_1k_input) + (output_tokens / 1000 * cost_per_1k_output)
        return response_text, total_cost

    async def _generate_anthropic(
        self, model_name: str, messages: List[Dict], max_tokens: int, temperature: float, stream: bool
    ) -> Tuple[str, float]:
        """Generate text using Anthropic API."""
        if not self.anthropic_api_key:
            raise ValueError("Anthropic API key not set.")

        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model_name,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": stream,
        }
        response = await self.client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        response_text = data["content"][0]["text"]

        # Calculate cost based on usage
        usage = data.get("usage", {})
        input_tokens = usage.get("input_tokens", 0)
        output_tokens = usage.get("output_tokens", 0)
        cost_per_1k_input = self.model_costs.get(f"{model_name}_input", self.model_costs.get(model_name, 0.0))
        cost_per_1k_output = self.model_costs.get(f"{model_name}_output", self.model_costs.get(model_name, 0.0))
        total_cost = (input_tokens / 1000 * cost_per_1k_input) + (output_tokens / 1000 * cost_per_1k_output)
        return response_text, total_cost

    async def _generate_google(
        self, model_name: str, messages: List[Dict], max_tokens: int, temperature: float, stream: bool
    ) -> Tuple[str, float]:
        """Generate text using Google Gemini API."""
        if not self.google_api_key:
            raise ValueError("Google API key not set.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={self.google_api_key}"
        
        # Convert messages to Gemini format
        gemini_messages = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            gemini_messages.append({"role": role, "parts": [{"text": msg["content"]}]})

        payload = {
            "contents": gemini_messages,
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }
        response = await self.client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        response_text = data["candidates"][0]["content"]["parts"][0]["text"]

        # Simple token count for cost estimation
        input_tokens = sum(len(m["content"].split()) for m in messages)
        output_tokens = len(response_text.split())
        cost = (input_tokens + output_tokens) / 1000 * self.model_costs.get(model_name, 0.0005)
        return response_text, cost

    async def close(self):
        await self.client.aclose()


# Mock router for testing when Ollama is not available
class _MockRouter:
    async def generate(self, prompt: str, **kwargs):
        return {"text": f"[MOCK] Response to: {prompt[:50]}...", "model": "mock", "cost": 0.0}
    async def close(self):
        pass