import pytest

from nexus.core.domain.observability import EvalCaseInput, EvalRunRequest
from nexus.infrastructure.observability.metrics import MetricsRegistry
from nexus.infrastructure.observability.rate_limiter import (
    RateLimitExceededError,
    SlidingWindowRateLimiter,
)
from nexus.services.eval_service import EvalService


def test_sliding_window_rate_limiter_enforces_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0)
    limiter.check_and_consume("client-a")
    limiter.check_and_consume("client-a")

    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.check_and_consume("client-a")

    assert exc_info.value.retry_after_seconds >= 1


def test_eval_service_checks_keywords_citations_and_token_budget() -> None:
    service = EvalService()
    response = service.run_suite(
        EvalRunRequest(
            suite_name="rag-grounding-v1",
            cases=[
                EvalCaseInput(
                    case_id="case-pass",
                    prompt="How does hybrid retrieval work?",
                    answer="Hybrid retrieval blends pgvector cosine similarity with FTS [1].",
                    expected_keywords=["pgvector", "cosine similarity"],
                    require_citations=True,
                    max_tokens_allowed=1000,
                    tokens_used=240,
                ),
                EvalCaseInput(
                    case_id="case-fail",
                    prompt="Missing citation and over budget?",
                    answer="Uncited answer without matching terms.",
                    expected_keywords=["checkpoint"],
                    require_citations=True,
                    max_tokens_allowed=200,
                    tokens_used=500,
                ),
            ],
        )
    )

    assert response.total_cases == 2
    assert response.passed_cases == 1
    assert response.pass_rate == 0.5
    assert response.results[0].passed is True
    assert response.results[0].citation_present is True
    assert response.results[1].passed is False
    assert len(response.results[1].reasons) == 3


def test_metrics_registry_renders_prometheus_counters() -> None:
    registry = MetricsRegistry()
    registry.record_request(method="GET", path="/health", status_code=200, duration_ms=4.25)
    registry.record_eval_run(passed_count=3)

    rendered = registry.render_prometheus()
    assert 'nexus_http_requests_total{method="GET",path="/health",status="200"} 1' in rendered
    assert "nexus_eval_runs_total 1" in rendered
    assert "nexus_eval_cases_passed_total 3" in rendered