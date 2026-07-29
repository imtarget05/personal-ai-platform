"""Workflow template matcher — maps orchestrator plan -> n8n workflow template."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import yaml

TEMPLATE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "orchestration", "n8n-workflows", "templates",
)


@dataclass
class WorkflowTemplate:
    id: str
    name: str
    description: str = ""
    actions: List[str] = field(default_factory=list)
    required_agents: List[str] = field(default_factory=list)
    optional_agents: List[str] = field(default_factory=list)
    webhook_path: str = ""
    nodes: List[Dict[str, Any]] = field(default_factory=list)
    min_confidence: float = 0.7


@dataclass
class MatchedTemplate:
    template: WorkflowTemplate
    confidence: float
    node_mapping: Dict[str, str]


class WorkflowTemplateMatcher:
    """Match task plan -> best workflow template."""

    def __init__(self, template_dir: str = TEMPLATE_DIR):
        self.template_dir = template_dir
        self.templates: Dict[str, WorkflowTemplate] = {}
        self._load_templates()

    def _load_templates(self):
        if not os.path.isdir(self.template_dir):
            return
        for fn in os.listdir(self.template_dir):
            if fn.endswith((".yaml", ".yml")):
                path = os.path.join(self.template_dir, fn)
                try:
                    with open(path) as f:
                        data = yaml.safe_load(f)
                    tmpl = WorkflowTemplate(
                        id=data.get("id", fn.replace(".yaml", "")),
                        name=data.get("name", ""),
                        description=data.get("description", ""),
                        actions=data.get("match", {}).get("required_actions", []),
                        required_agents=data.get("match", {}).get("required_agents", []),
                        optional_agents=data.get("match", {}).get("optional_agents", []),
                        webhook_path=data.get("workflow", {}).get("webhook", {}).get("path", ""),
                        nodes=data.get("workflow", {}).get("nodes", []),
                        min_confidence=data.get("match", {}).get("min_confidence", 0.7),
                    )
                    self.templates[tmpl.id] = tmpl
                except Exception as e:
                    print(f"[WorkflowTemplateMatcher] Failed to load {fn}: {e}")

    def match(self, plan) -> Optional[MatchedTemplate]:
        """Match a Plan object against templates."""
        plan_actions = set()
        plan_agents = set()
        for task in getattr(plan, "sub_tasks", []):
            agent = getattr(task, "agent_name", "")
            if agent:
                plan_agents.add(agent)
            prompt = getattr(task, "prompt", "")
            if "email" in prompt.lower() or "mail" in prompt.lower():
                plan_actions.add("send_email")
            if "research" in prompt.lower() or "search" in prompt.lower():
                plan_actions.add("research")
            if "summarize" in prompt.lower() or "summary" in prompt.lower():
                plan_actions.add("summarize")
            if "slack" in prompt.lower():
                plan_actions.add("notify_slack")
            if "code" in prompt.lower():
                plan_actions.add("generate_code")
            if "video" in prompt.lower():
                plan_actions.add("create_video")
            if "image" in prompt.lower():
                plan_actions.add("generate_image")
            if "social" in prompt.lower() or "post" in prompt.lower():
                plan_actions.add("social_post")

        if not plan_actions:
            return None

        candidates = []
        for tmpl in self.templates.values():
            score = self._score(plan_actions, plan_agents, tmpl)
            if score >= tmpl.min_confidence:
                candidates.append((score, tmpl))

        if not candidates:
            return None
        candidates.sort(key=lambda x: -x[0])
        best_score, best = candidates[0]
        node_mapping = self._build_node_mapping(plan, best)
        return MatchedTemplate(template=best, confidence=best_score, node_mapping=node_mapping)

    def _score(self, actions: set, agents: set, tmpl: WorkflowTemplate) -> float:
        score = 0.0
        required_ok = all(a in tmpl.actions for a in actions if a in ("research", "summarize", "send_email", "notify_slack", "social_post"))
        if not required_ok:
            return 0.0
        score += 0.4
        optional_match = sum(1 for a in actions if a in tmpl.actions)
        optional_ratio = optional_match / max(len(actions), 1)
        score += 0.2 * optional_ratio
        agent_match = sum(1 for a in agents if a in tmpl.required_agents or a in tmpl.optional_agents)
        agent_ratio = agent_match / max(len(agents), 1)
        score += 0.2 * agent_ratio
        if tmpl.nodes:
            score += 0.2
        return min(score, 1.0)

    def _build_node_mapping(self, plan, tmpl: WorkflowTemplate) -> Dict[str, str]:
        mapping = {}
        tasks = getattr(plan, "sub_tasks", [])
        for i, task in enumerate(tasks):
            agent = getattr(task, "agent_name", "")
            if agent:
                mapping[agent] = f"step_{i}"
        return mapping
