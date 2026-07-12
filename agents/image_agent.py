#!/usr/bin/env python3
"""
Image Agent — Personal AI Platform
===================================

Agent tạo/xử lý ảnh. Hỗ trợ:
- Text-to-image (Stable Diffusion, DALL-E)
- Image-to-image
- Upscaling
- Style transfer
"""

import os
import logging
import httpx
from typing import Any, Dict, Optional

from agents.base import BaseAgent

logger = logging.getLogger(__name__)


class ImageAgent(BaseAgent):
    """
    Agent tạo ảnh từ text prompt.
    Backend: Stable Diffusion WebUI API hoặc OpenAI DALL-E.
    """

    def __init__(self):
        super().__init__(
            name="image",
            system_prompt="""Bạn là image prompt engineer. Khi user yêu cầu tạo ảnh:
1. Phân tích yêu cầu
2. Tạo detailed image prompt bằng tiếng Anh (cho Stable Diffusion)
3. Chọn style phù hợp (photorealistic, illustration, anime, etc.)
4. Specify: aspect ratio, quality, lighting, mood
5. Output: optimized prompt + negative prompt + parameters""",
            preferred_model="qwen2.5:7b",
        )

        self.sd_api_url = os.getenv("SD_API_URL", "http://localhost:7860")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")

    async def run(
        self,
        prompt: str,
        model: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Generate image. Pipeline:
        1. Optimize prompt via LLM
        2. Call image generation API
        3. Return image path/URL
        """
        import time
        start = time.time()

        # Step 1: Optimize prompt
        optimization_prompt = f"""Tạo image prompt chi tiết cho Stable Diffusion từ yêu cầu:
"{prompt}"

Output format:
PROMPT: <detailed english prompt>
NEGATIVE: <things to avoid>
STYLE: <photorealistic/illustration/anime/etc>
ASPECT: <1:1/16:9/9:16/etc>
STEPS: <20-50>
CFG: <7-12>"""

        try:
            llm_result = await self.router.generate(
                prompt=optimization_prompt,
                model=self.preferred_model,
                system_prompt=self.system_prompt,
            )
            optimized = llm_result.get("text", prompt)

            # Step 2: Try Stable Diffusion first
            image_url = await self._generate_sd(optimized)

            # Fallback to OpenAI if SD fails
            if not image_url and self.openai_api_key:
                image_url = await self._generate_dalle(optimized)

            latency = time.time() - start

            return {
                "agent": self.name,
                "output": image_url or "Image generation failed",
                "optimized_prompt": optimized,
                "latency_sec": round(latency, 2),
                "cost": 0.02 if image_url else 0.0,
                "model_used": "stable-diffusion" if image_url else "none",
                "attempts": 1,
                "evaluation": {"quality_score": 0.9 if image_url else 0.0},
                "success": bool(image_url),
            }

        except Exception as e:
            logger.error(f"[{self.name}] Error: {e}")
            return {
                "agent": self.name,
                "output": f"Error: {e}",
                "latency_sec": round(time.time() - start, 2),
                "cost": 0.0,
                "model_used": "none",
                "attempts": 1,
                "evaluation": {"quality_score": 0.0, "status": "error"},
                "success": False,
                "error": str(e),
            }

    async def _generate_sd(self, prompt: str) -> Optional[str]:
        """Call Stable Diffusion WebUI API."""
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"{self.sd_api_url}/sdapi/v1/txt2img",
                    json={
                        "prompt": prompt,
                        "negative_prompt": "ugly, blurry, low quality",
                        "steps": 30,
                        "cfg_scale": 7,
                        "width": 1024,
                        "height": 1024,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    # Save image to disk
                    import base64
                    img_data = base64.b64decode(data["images"][0])
                    output_path = f"/tmp/sd_output_{int(time.time())}.png"
                    with open(output_path, "wb") as f:
                        f.write(img_data)
                    return output_path
        except Exception as e:
            logger.warning(f"SD API failed: {e}")
        return None

    async def _generate_dalle(self, prompt: str) -> Optional[str]:
        """Call OpenAI DALL-E API."""
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/images/generations",
                    headers={"Authorization": f"Bearer {self.openai_api_key}"},
                    json={
                        "model": "dall-e-3",
                        "prompt": prompt,
                        "n": 1,
                        "size": "1024x1024",
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data["data"][0]["url"]
        except Exception as e:
            logger.warning(f"DALL-E API failed: {e}")
        return None