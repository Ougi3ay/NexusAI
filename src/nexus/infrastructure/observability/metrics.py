import threading
import time
from collections import defaultdict


class MetricsRegistry:
    """Lightweight in-process HTTP and evaluation metrics collector."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._request_counts: dict[tuple[str, str, int], int] = defaultdict(int)
        self._latency_sum_ms: dict[tuple[str, str], float] = defaultdict(float)
        self._latency_count: dict[tuple[str, str], int] = defaultdict(int)
        self._eval_runs_total: int = 0
        self._eval_cases_passed: int = 0

    def record_request(
        self, *, method: str, path: str, status_code: int, duration_ms: float
    ) -> None:
        with self._lock:
            self._request_counts[(method.upper(), path, status_code)] += 1
            self._latency_sum_ms[(method.upper(), path)] += duration_ms
            self._latency_count[(method.upper(), path)] += 1

    def record_eval_run(self, *, passed_count: int) -> None:
        with self._lock:
            self._eval_runs_total += 1
            self._eval_cases_passed += passed_count

    def render_prometheus(self) -> str:
        lines: list[str] = [
            "# HELP nexus_http_requests_total Total HTTP requests by method, path, and status.",
            "# TYPE nexus_http_requests_total counter",
        ]
        with self._lock:
            for (method, path, status), count in sorted(self._request_counts.items()):
                lines.append(
                    f'nexus_http_requests_total'
                    f'{{method="{method}",path="{path}",status="{status}"}} '
                    f"{count}"
                )

            lines.extend(
                [
                    "# HELP nexus_http_request_duration_ms_sum Cumulative request latency in ms.",
                    "# TYPE nexus_http_request_duration_ms_sum counter",
                ]
            )
            for (method, path), total_ms in sorted(self._latency_sum_ms.items()):
                lines.append(
                    f'nexus_http_request_duration_ms_sum{{method="{method}",path="{path}"}} '
                    f"{total_ms:.2f}"
                )

            lines.extend(
                [
                    "# HELP nexus_eval_runs_total Total evaluation suite executions.",
                    "# TYPE nexus_eval_runs_total counter",
                    f"nexus_eval_runs_total {self._eval_runs_total}",
                    "# HELP nexus_eval_cases_passed_total Total passed evaluation cases.",
                    "# TYPE nexus_eval_cases_passed_total counter",
                    f"nexus_eval_cases_passed_total {self._eval_cases_passed}",
                ]
            )
        return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()


class Timer:
    """Elapsed millisecond timer for request and evaluation spans."""

    def __init__(self) -> None:
        self._start = time.perf_counter()

    @property
    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._start) * 1000.0
