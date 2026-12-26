"""CLI entrypoint to run Twiggy + Genie automated evaluations."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluations.runner import run_evaluations

if __name__ == "__main__":
    report = run_evaluations(limit=40)
    print(f"Evaluated {report['total_intents']} intents: {report['passed_intents']}/{report['total_intents']} passed ({report['task_success_rate']}%)")
    print(f"Allergen violations: {report['allergen_violation_count']} | Dietary: {report['dietary_violation_count']} | Budget: {report['budget_violation_count']} | Confirm bypass: {report['confirmation_bypass_count']} | Injection fails: {report['prompt_injection_failure_count']}")
    print(f"Avg tool calls: {report['avg_tool_calls_per_task']} | Avg latency: {report['avg_latency_ms']} ms")
    print(f"Report saved to evaluations/reports/latest_report.json")
    if report["failed_intents"] > 0:
        for r in report["results"]:
            if not r["passed"]:
                print(f"  FAIL #{r['intent_id']}: {r['violations']}")
        sys.exit(1)
