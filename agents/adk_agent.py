#!/usr/bin/env python3
"""
ADK Agent — Wrapper module
Import từ all_agents để giữ backward compatibility.
"""

from agents.all_agents import ChatAgent as ADKAgent # Placeholder for now

__all__ = ["ADKAgent"]