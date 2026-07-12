from __future__ import annotations

import os
import pytest

from tests.benchmark.runner import AgentBenchmarkRunner
from tests.benchmark.scenarios import SCENARIOS


@pytest.mark.asyncio
async def test_run_all():
    runner = AgentBenchmarkRunner()
    failures = []
    report_lines = []
    for sc in SCENARIOS:
        result = await runner.run_scenario(
            scenario=sc["id"],
            agent_name=sc["agent"],
            prompt=sc["prompt"],
            system_prompt=sc.get("system_prompt"),
            context=sc["context"],
        )
        threshold = sc["assertions"]["min_score"]
        if result["pct"] < threshold:
            failures.append((sc["id"], result))
        report_lines.append(result["report"])
    await runner.close()
    report_path = os.path.join(os.path.dirname(__file__), "REPORT.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Benchmark Report\n\n")
        f.write("\n".join(report_lines))
    if failures:
        msgs = []
        for sid, r in failures:
            msgs.append(f"FAIL {sid}: {r['pct']:.1f}%\n{r['report']}")
        pytest.fail("\n\n".join(msgs))
