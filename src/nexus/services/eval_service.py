import re

from nexus.core.domain.observability import (
    EvalCaseInput,
    EvalCaseResult,
    EvalRunRequest,
    EvalRunResponse,
)
from nexus.infrastructure.observability.metrics import metrics_registry

_CITATION_PATTERN = re.compile(r"\[\d+\]")


def _evaluate_case(case: EvalCaseInput) -> EvalCaseResult:
    reasons: list[str] = []
    answer_lower = case.answer.lower()

    if case.expected_keywords:
        matched = sum(1 for kw in case.expected_keywords if kw.lower() in answer_lower)
        coverage = matched / len(case.expected_keywords)
    else:
        coverage = 1.0

    if coverage < 1.0:
        reasons.append(f"Keyword coverage {coverage:.0%} below 100%")

    has_citation = bool(_CITATION_PATTERN.search(case.answer))
    if case.require_citations and not has_citation:
        reasons.append("Missing required inline citation marker such as [1]")

    within_budget = case.tokens_used <= case.max_tokens_allowed
    if not within_budget:
        reasons.append(
            f"Token usage ({case.tokens_used}) exceeded budget ({case.max_tokens_allowed})"
        )

    passed = len(reasons) == 0
    return EvalCaseResult(
        case_id=case.case_id,
        passed=passed,
        keyword_coverage=round(coverage, 4),
        citation_present=has_citation,
        within_token_budget=within_budget,
        reasons=reasons,
    )


class EvalService:
    """Runs deterministic quality, citation, and token-budget evaluations."""

    def run_suite(self, request: EvalRunRequest) -> EvalRunResponse:
        results = [_evaluate_case(c) for c in request.cases]
        passed_count = sum(1 for r in results if r.passed)
        total_count = len(results)
        pass_rate = round(passed_count / total_count, 4) if total_count else 0.0
        metrics_registry.record_eval_run(passed_count=passed_count)

        return EvalRunResponse(
            suite_name=request.suite_name,
            total_cases=total_count,
            passed_cases=passed_count,
            pass_rate=pass_rate,
            results=results,
        )
