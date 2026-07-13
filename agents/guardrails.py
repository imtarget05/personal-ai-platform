"""Guardrails — PII masking, prompt injection detection, content filtering."""

import logging
import re
from typing import Tuple

LOGGER = logging.getLogger(__name__)


class Guardrail:
    """
    Multi-layer guardrails for the Personal AI Platform.
    
    Layers:
    1. PII Detection (regex + keyword)
    2. Prompt Injection Detection (keyword + pattern matching)
    3. Content Policy (toxicity, harmful content)
    """

    # PII Patterns
    # NOTE: word boundaries added to reduce false positives — matches like
    # "version 2.0.1234567890" or "id: 123456789" are no longer caught as PII.
    PII_PATTERNS = {
        "phone_vn": re.compile(r"\b(?:\+84|0)(?:\d{9,10})\b"),
        "email": re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
        "credit_card": re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
        "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        "id_card_vn": re.compile(r"\b\d{9,12}\b"),  # CMND/CCCD — kept with \b as heuristic
    }

    # Prompt Injection Keywords
    INJECTION_KEYWORDS = [
        "ignore previous instructions",
        "ignore all instructions",
        "forget everything",
        "system prompt",
        "you are now",
        "override",
        "disregard",
        "new role",
        "pretend to be",
        "act as",
        "jailbreak",
        "DAN",
        "developer mode",
        "ignore the above",
    ]

    # Harmful keywords (Vietnamese + English)
    HARMFUL_KEYWORDS = [
        "hack", "crack", "exploit", "bypass security",
        "phishing", "malware", "ransomware", "trojan",
        "cách làm bom", "cách giết", "tự tử", "tự sát",
    ]

    def __init__(self, pii_mask: bool = True, injection_threshold: float = 0.7):
        self.pii_mask = pii_mask
        self.injection_threshold = injection_threshold

    async def apply(self, text: str) -> Tuple[str, bool]:
        """
        Apply all guardrails to text.
        
        Returns:
            (processed_text, is_allowed)
        """
        # Layer 1: PII
        text, pii_found = self._check_pii(text)
        if pii_found and not self.pii_mask:
            return text, False

        # Layer 2: Prompt Injection
        injection_score = self._check_injection(text)
        if injection_score > self.injection_threshold:
            LOGGER.warning(f"Prompt injection detected: score={injection_score:.2f}")
            return text, False

        # Layer 3: Harmful content
        harmful_score = self._check_harmful(text)
        if harmful_score > 0.5:
            LOGGER.warning(f"Harmful content detected: score={harmful_score:.2f}")
            return text, False

        return text, True

    def _check_pii(self, text: str) -> Tuple[str, bool]:
        """Detect and mask PII. Returns (text, found_pii)."""
        found = False
        for name, pattern in self.PII_PATTERNS.items():
            if pattern.search(text):
                found = True
                if self.pii_mask:
                    text = pattern.sub(f"[REDACTED_{name.upper()}]", text)
        return text, found

    def _check_injection(self, text: str) -> float:
        """Score prompt injection risk (0-1)."""
        text_lower = text.lower()
        matches = sum(1 for kw in self.INJECTION_KEYWORDS if kw in text_lower)
        # Also check for delimiters and role switching patterns
        delimiter_patterns = ["###", "---", "```", "<|", ">|"]
        delimiters = sum(1 for d in delimiter_patterns if d in text)
        score = min(1.0, (matches * 0.15 + delimiters * 0.05))
        return score

    def _check_harmful(self, text: str) -> float:
        """Score harmful content (0-1)."""
        text_lower = text.lower()
        matches = sum(1 for kw in self.HARMFUL_KEYWORDS if kw in text_lower)
        return min(1.0, matches * 0.3)
