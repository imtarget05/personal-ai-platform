from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class CriterionScore:
    name: str
    score: int
    max_score: int = 10
    note: str = ""

    @property
    def pct(self) -> float:
        return self.score / self.max_score * 100


@dataclass
class BenchmarkResult:
    scenario: str
    agent: str
    passed: bool
    criteria: List[CriterionScore]
    output: str
    latency_sec: float
    total_score: float = 0.0
    max_score: float = 100.0

    def __post_init__(self) -> None:
        self.total_score = sum(c.score for c in self.criteria)
        self.max_score = sum(c.max_score for c in self.criteria)


def score_accuracy(output: str, context: Dict[str, Any]) -> CriterionScore:
    required = context.get("required_keywords", [])
    forbidden = context.get("forbidden_keywords", [])
    text = output.lower()
    hits = sum(1 for kw in required if kw.lower() in text) if required else 1
    misses = sum(1 for kw in forbidden if kw.lower() in text) if forbidden else 0
    score = min(10, max(0, 4 + hits * 2 - misses * 3))
    return CriterionScore(name="accuracy", score=score, note=f"hits={hits}, misses={misses}")


def score_reasoning(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 4
    text = output.lower()
    if any(k in text for k in ["bước", "step", "reason", "vì", "because", "do đó", "therefore"]): score += 2
    if re.search(r"(\n\d+\.|\n- )", output): score += 2
    if any(k in text for k in ["tradeoff", "trade-off", "ưu nhược", "risk", "alternative"]): score += 2
    return CriterionScore(name="reasoning", score=min(10, score))


def score_code_quality(output: str, context: Dict[str, Any]) -> CriterionScore:
    if not context.get("expect_code"):
        return CriterionScore(name="code_quality", score=10, note="N/A")
    score = 3
    if "```" in output:
        score += 2
    if re.search(r"```(python|javascript|typescript|yaml|dockerfile|bash)", output, re.I): score += 2
    if any(k in output for k in ["def ", "class ", "function ", "const "]): score += 1
    if any(k in output for k in ["try:", "except", "catch"]): score += 1
    if any(k in output for k in ["test", "pytest", "jest", "assert"]): score += 1
    return CriterionScore(name="code_quality", score=min(10, score))


def score_creativity(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 5
    lines = [l.strip() for l in output.splitlines() if l.strip()]
    if len(lines) >= 5: score += 2
    if any(k in output.lower() for k in ["insight", "insightful", "opportunity", "opportunities", "differentiation"]): score += 2
    if len(set(lines)) / max(1, len(lines)) > 0.8: score += 1
    return CriterionScore(name="creativity", score=min(10, score))


def score_instruction_following(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 6
    required_sections = context.get("required_sections", [])
    if required_sections:
        hits = sum(1 for s in required_sections if s.lower() in output.lower())
        score = min(10, max(0, 3 + hits * 2))
    if context.get("required_language"):
        score += 1 if context["required_language"].lower() in output.lower() else -1
    if context.get("must_have_json") and '"' in output and '{' in output:
        score += 1
    return CriterionScore(name="instruction_following", score=min(10, max(0, score)))


def score_speed(latency_sec: float, context: Dict[str, Any]) -> CriterionScore:
    threshold = context.get("latency_threshold_sec", 120)
    score = 3 if latency_sec > threshold else 6
    if latency_sec <= threshold * 0.3: score = 10
    elif latency_sec <= threshold * 0.6: score = 8
    elif latency_sec <= threshold: score = 6
    return CriterionScore(name="speed", score=score, note=f"{latency_sec:.2f}s")


def score_output_formatting(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 5
    if re.search(r"^#+\s", output, re.MULTILINE): score += 1
    if re.search(r"^(\d+\.|- )", output, re.MULTILINE): score += 1
    if "```" in output: score += 1
    if "|" in output and "---" in output: score += 1
    if re.search(r"\*\*[^*]+\*\*", output): score += 1
    if len(output) < 20: score -= 2
    return CriterionScore(name="output_formatting", score=min(10, score))


def score_tool_use(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 6
    if context.get("rag_used") and any(k in output for k in ["[Doc", "Nguồn:", "source:"]): score += 2
    if context.get("used_tools"): score += 2
    return CriterionScore(name="tool_use", score=min(10, score))


def score_multi_agent(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 5
    if context.get("multi_agent"):
        roles = ["CEO","CTO","Marketing","Engineer","QA","Manager","Researcher","Analyst"]
        hits = sum(1 for r in roles if r.lower() in output.lower())
        score = min(10, 3 + hits * 2)
        if "consensus" in output.lower() or "đồng thuận" in output.lower(): score += 1
    return CriterionScore(name="multi_agent", score=min(10, score))


def score_production_readiness(output: str, context: Dict[str, Any]) -> CriterionScore:
    score = 5
    keywords = ["docker","kubernetes","monitor","backup","disaster","security","rollback","terraform","ci/cd","prometheus","grafana"]
    hits = sum(1 for kw in keywords if kw in output.lower())
    score = min(10, 3 + hits * 2)
    return CriterionScore(name="production_readiness", score=min(10, score))


def grade(output: str, context: Dict[str, Any], latency_sec: float) -> BenchmarkResult:
    criteria = [
        score_accuracy(output, context),
        score_reasoning(output, context),
        score_code_quality(output, context),
        score_creativity(output, context),
        score_instruction_following(output, context),
        score_speed(latency_sec, context),
        score_output_formatting(output, context),
        score_tool_use(output, context),
        score_multi_agent(output, context),
        score_production_readiness(output, context),
    ]
    total = sum(c.score for c in criteria)
    return BenchmarkResult(
        scenario=context.get("scenario", "unknown"),
        agent=context.get("agent", "unknown"),
        passed=total >= 60,
        criteria=criteria,
        output=output,
        latency_sec=latency_sec,
        total_score=total,
    )


def format_report(result: BenchmarkResult) -> str:
    lines = [
        f"## Benchmark: {result.scenario}",
        f"- Agent: `{result.agent}`",
        f"- Latency: {result.latency_sec:.2f}s",
        f"- Score: {result.total_score:.1f}/{result.max_score:.0f} ({result.total_score/result.max_score*100:.1f}%) - {'PASS' if result.passed else 'FAIL'}",
        "",
        "| Criterion | Score | Note |",
        "|-----------|-------|------|",
    ]
    for c in result.criteria:
        lines.append(f"| {c.name} | {c.score}/{c.max_score} | {c.note} |")
    lines.extend(["", "---", ""])
    return "\n".join(lines)
