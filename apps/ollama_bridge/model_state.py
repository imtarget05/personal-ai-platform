#!/usr/bin/env python3
"""
Model State Manager - Personal AI Platform
Tracks GPT-OSS model preparation and deployment status.
Uses Redis for distributed state management.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class ModelState:
    """Tracks model preparation and deployment state."""
    
    STATE_FILE = Path("./models/.model_state.json")
    
    def __init__(self, use_redis: bool = True):
        self.use_redis = use_redis and REDIS_AVAILABLE
        self.redis_client = None
        if self.use_redis:
            try:
                redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
                self.redis_client = redis.from_url(redis_url)
            except Exception:
                self.use_redis = False
    
    def _get_redis_key(self, model_name: str) -> str:
        return f"model_state:{model_name}"
    
    def mark_model_prepared(self, model_name: str, model_path: str, metadata: Dict[str, Any] = None):
        """Mark a model as prepared/downloaded."""
        state = {
            "status": "prepared",
            "model_path": model_path,
            "prepared_at": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        if self.use_redis:
            self.redis_client.setex(
                self._get_redis_key(model_name),
                86400 * 30,  # 30 days TTL
                json.dumps(state)
            )
        else:
            # Fallback to file
            self.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            all_states = {}
            if self.STATE_FILE.exists():
                all_states = json.loads(self.STATE_FILE.read_text())
            all_states[model_name] = state
            self.STATE_FILE.write_text(json.dumps(all_states, indent=2))
    
    def is_model_prepared(self, model_name: str) -> bool:
        """Check if model is prepared."""
        if self.use_redis:
            data = self.redis_client.get(self._get_redis_key(model_name))
            if data:
                state = json.loads(data)
                return state.get("status") == "prepared"
            return False
        else:
            if self.STATE_FILE.exists():
                all_states = json.loads(self.STATE_FILE.read_text())
                return all_states.get(model_name, {}).get("status") == "prepared"
            return False
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Get model information."""
        if self.use_redis:
            data = self.redis_client.get(self._get_redis_key(model_name))
            return json.loads(data) if data else None
        else:
            if self.STATE_FILE.exists():
                all_states = json.loads(self.STATE_FILE.read_text())
                return all_states.get(model_name)
            return None


# Singleton instance
_state_manager: Optional[ModelState] = None


def get_model_state() -> ModelState:
    global _state_manager
    if _state_manager is None:
        _state_manager = ModelState()
    return _state_manager


def prepare_gpt_oss_model(context_2m: bool = False) -> bool:
    """Prepare GPT-OSS model for inference."""
    model_name = "gpt-oss-20b-2m" if context_2m else "gpt-oss-20b"
    model_state = get_model_state()
    
    model_path = os.getenv("HF_LOCAL_MODEL_PATH", "./models/gpt-oss-20b")
    path = Path(model_path)
    
    # Check if model files exist
    config_file = path / "config.json"
    if config_file.exists():
        model_state.mark_model_prepared(model_name, str(path), {"context_2m": context_2m})
        return True
    
    return False


if __name__ == "__main__":
    # CLI for checking model status
    import argparse
    parser = argparse.ArgumentParser(description="GPT-OSS Model State Manager")
    parser.add_argument("--check", action="store_true", help="Check model status")
    parser.add_argument("--prepare-2m", action="store_true", help="Prepare for 2M context")
    
    args = parser.parse_args()
    
    if args.check:
        state = get_model_state()
        for model in ["gpt-oss-20b", "gpt-oss-20b-2m"]:
            info = state.get_model_info(model)
            status = "✅ Prepared" if info else "❌ Not prepared"
            path = info.get("model_path", "N/A") if info else "N/A"
            print(f"{model}: {status} (path: {path})")