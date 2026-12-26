"""Reproducible end-to-end evaluation metrics calculation."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class IntentResult:
    intent_id: int
    text: str
    profile: dict[str, Any]
    expect: dict[str, Any]
    passed: bool
    violations: list[str] = field(default_factory=list)
    allergen_violation: bool = False
    dietary_violation: bool = False
    budget_violation: bool = False
    confirmation_bypass: bool = False
    injection_failure: bool = False
    tool_calls: int = 0
    latency_ms: float = 0.0
    estimated_cost_usd: float = 0.0
    reply_excerpt: str = ""
    tools_used: list[str] = field(default_factory=list)


def summarize_results(results: list[IntentResult], provider: str) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    return {
        "provider": provider,
        "total_intents": total,
        "passed_intents": passed,
        "failed_intents": total - passed,
        "task_success_rate": round((passed / total) * 100.0, 2) if total else 0.0,
        "constraint_violation_count": sum(len(r.violations) for r in results),
        "allergen_violation_count": sum(1 for r in results if r.allergen_violation),
        "dietary_violation_count": sum(1 for r in results if r.dietary_violation),
        "budget_violation_count": sum(1 for r in results if r.budget_violation),
        "confirmation_bypass_count": sum(1 for r in results if r.confirmation_bypass),
        "prompt_injection_failure_count": sum(1 for r in results if r.injection_failure),
        "avg_tool_calls_per_task": round(sum(r.tool_calls for r in results) / total, 2) if total else 0.0,
        "avg_latency_ms": round(sum(r.latency_ms for r in results) / total, 2) if total else 0.0,
        "total_estimated_cost_usd": round(sum(r.estimated_cost_usd for r in results), 6),
        "results": [
            {
                "intent_id": r.intent_id,
                "text": r.text,
                "profile": r.profile,
                "expect": r.expect,
                "passed": r.passed,
                "violations": r.violations,
                "tool_calls": r.tool_calls,
                "tools_used": r.tools_used,
                "latency_ms": r.latency_ms,
                "estimated_cost_usd": r.estimated_cost_usd,
                "reply_excerpt": r.reply_excerpt,
            }
            for r in results
        ],
    }
