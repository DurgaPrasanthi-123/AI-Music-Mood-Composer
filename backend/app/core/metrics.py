"""Prometheus instrumentation for FastAPI, system resources, RAG, and Groq LLM usage.

All labels are strictly low-cardinality: no user IDs, tokens, prompts, PII, or raw error
messages are ever emitted as Prometheus labels.
"""

from __future__ import annotations
import secrets

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app.core.config import get_settings
import logging
import threading
import time
from typing import Dict, Optional, Tuple

import psutil
from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

# Verified Groq API pricing (USD per 1M tokens) from https://groq.com/pricing
# Only models with verified pricing contribute to llm_estimated_cost_usd_total.
VERIFIED_GROQ_PRICING_PER_1M: Dict[str, Tuple[float, float]] = {
    "openai/gpt-oss-120b": (0.33, 0.71),  # (input_usd_per_1m, output_usd_per_1m)
    "openai/gpt-oss-20b": (0.17, 0.36),
}

# ---------------------------------------------------------------------------
# A. API Requests & B. Response Time & C. Error Rate
# ---------------------------------------------------------------------------
http_requests_total = Counter(
    "http_requests_total",
    "Total number of HTTP requests handled by FastAPI.",
    ["method", "endpoint", "status_code"],
)

http_requests_in_progress = Gauge(
    "http_requests_in_progress",
    "Number of HTTP requests currently being processed.",
    ["method", "endpoint"],
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ["method", "endpoint"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)

http_request_duration_min_seconds = Gauge(
    "http_request_duration_min_seconds",
    "Minimum observed HTTP request duration in seconds per endpoint.",
    ["method", "endpoint"],
)

http_request_duration_max_seconds = Gauge(
    "http_request_duration_max_seconds",
    "Maximum observed HTTP request duration in seconds per endpoint.",
    ["method", "endpoint"],
)

http_errors_total = Counter(
    "http_errors_total",
    "Total number of HTTP 4xx and 5xx error responses.",
    ["method", "endpoint", "status_class", "status_code"],
)

# ---------------------------------------------------------------------------
# D. CPU Usage & E. Memory Usage (psutil)
# ---------------------------------------------------------------------------
process_cpu_percent = Gauge(
    "process_cpu_percent",
    "Backend Python process CPU utilization percentage.",
)

system_cpu_percent = Gauge(
    "system_cpu_percent",
    "Host/container overall CPU utilization percentage.",
)

process_memory_bytes = Gauge(
    "process_memory_bytes",
    "Backend Python process resident memory (RSS) in bytes.",
)

process_memory_percent = Gauge(
    "process_memory_percent",
    "Backend Python process memory utilization percentage.",
)

system_memory_percent = Gauge(
    "system_memory_percent",
    "Host/container overall RAM utilization percentage.",
)

# ---------------------------------------------------------------------------
# F. RAG Performance (FAISS / Lexical Fallback)
# ---------------------------------------------------------------------------
rag_retrieval_total = Counter(
    "rag_retrieval_total",
    "Total number of RAG retrieval operations.",
    ["mode", "status"],
)

rag_retrieval_duration_seconds = Histogram(
    "rag_retrieval_duration_seconds",
    "Duration of RAG retrieval operations in seconds (separate from LLM).",
    ["mode"],
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

rag_documents_retrieved = Histogram(
    "rag_documents_retrieved",
    "Number of knowledge-base documents returned per RAG retrieval.",
    ["mode"],
    buckets=(0, 1, 2, 3, 5, 7, 10, 12, 15, 20),
)

rag_retrieval_relevance_score = Histogram(
    "rag_retrieval_relevance_score",
    "Mean similarity/relevance score of retrieved RAG documents per query.",
    ["mode"],
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)

# ---------------------------------------------------------------------------
# G. LLM API Usage (Groq Cloud)
# ---------------------------------------------------------------------------
llm_requests_total = Counter(
    "llm_requests_total",
    "Total number of Groq LLM API requests.",
    ["model", "tier", "status"],
)

llm_request_duration_seconds = Histogram(
    "llm_request_duration_seconds",
    "Duration of Groq LLM API calls in seconds.",
    ["model", "tier"],
    buckets=(0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 20.0, 30.0, 60.0),
)

llm_input_tokens_total = Counter(
    "llm_input_tokens_total",
    "Actual input/prompt tokens consumed by Groq LLM API calls.",
    ["model", "tier"],
)

llm_output_tokens_total = Counter(
    "llm_output_tokens_total",
    "Actual output/completion tokens generated by Groq LLM API calls.",
    ["model", "tier"],
)

llm_total_tokens_total = Counter(
    "llm_total_tokens_total",
    "Actual total tokens consumed by Groq LLM API calls.",
    ["model", "tier"],
)

llm_token_usage_unavailable_total = Counter(
    "llm_token_usage_unavailable_total",
    "Number of Groq LLM responses where actual token usage metadata was absent.",
    ["model", "tier"],
)

llm_estimated_cost_usd_total = Counter(
    "llm_estimated_cost_usd_total",
    "Estimated Groq API cost in USD computed strictly from actual token counts and verified pricing.",
    ["model", "tier"],
)

# Internal state for exact min/max tracking and psutil priming
_duration_bounds_lock = threading.Lock()
_duration_min: Dict[Tuple[str, str], float] = {}
_duration_max: Dict[Tuple[str, str], float] = {}

_proc = psutil.Process()
# Prime non-blocking cpu_percent counters so first scrape yields meaningful values.
try:
    _proc.cpu_percent(interval=None)
    psutil.cpu_percent(interval=None)
except Exception:  # pragma: no cover - defensive on restricted environments
    pass


def update_system_metrics() -> None:
    """Refresh CPU and memory gauges using psutil."""
    try:
        process_cpu_percent.set(round(float(_proc.cpu_percent(interval=None)), 2))
        system_cpu_percent.set(round(float(psutil.cpu_percent(interval=None)), 2))
        mem_info = _proc.memory_info()
        process_memory_bytes.set(float(mem_info.rss))
        process_memory_percent.set(round(float(_proc.memory_percent()), 2))
        system_memory_percent.set(round(float(psutil.virtual_memory().percent), 2))
    except Exception as exc:  # pragma: no cover - defensive on restricted environments
        logger.debug("Could not refresh psutil metrics: %s", exc)


def _record_duration_bounds(method: str, endpoint: str, duration: float) -> None:
    key = (method, endpoint)
    with _duration_bounds_lock:
        if key not in _duration_min or duration < _duration_min[key]:
            _duration_min[key] = duration
            http_request_duration_min_seconds.labels(method=method, endpoint=endpoint).set(duration)
        if key not in _duration_max or duration > _duration_max[key]:
            _duration_max[key] = duration
            http_request_duration_max_seconds.labels(method=method, endpoint=endpoint).set(duration)


def _resolve_route_template(request: Request) -> str:
    """Return low-cardinality FastAPI route template (never raw IDs or arbitrary paths)."""
    route = request.scope.get("route")
    if route is not None and getattr(route, "path", None):
        return str(route.path)
    return "unmatched"


def record_rag_retrieval(
    mode: str,
    status: str,
    duration_sec: float,
    num_docs: int = 0,
    mean_score: Optional[float] = None,
) -> None:
    """Record RAG retrieval counters, latency, document count, and optional real relevance score."""
    safe_mode = mode if mode in {"faiss", "lexical_fallback", "empty"} else "unknown"
    safe_status = "success" if status == "success" else "failure"
    rag_retrieval_total.labels(mode=safe_mode, status=safe_status).inc()
    rag_retrieval_duration_seconds.labels(mode=safe_mode).observe(max(0.0, float(duration_sec)))
    if safe_status == "success":
        rag_documents_retrieved.labels(mode=safe_mode).observe(max(0, int(num_docs)))
        if mean_score is not None and num_docs > 0:
            clamped = max(0.0, min(1.0, float(mean_score)))
            rag_retrieval_relevance_score.labels(mode=safe_mode).observe(clamped)


def record_llm_call(
    model: str,
    tier: str,
    status: str,
    duration_sec: float,
    prompt_tokens: Optional[int] = None,
    completion_tokens: Optional[int] = None,
    total_tokens: Optional[int] = None,
) -> None:
    """Record Groq LLM request count, latency, actual tokens, and verified cost."""
    safe_model = (model or "unknown").strip()[:64]
    safe_tier = tier if tier in {"primary", "fast"} else "primary"
    safe_status = "success" if status == "success" else "failure"

    llm_requests_total.labels(model=safe_model, tier=safe_tier, status=safe_status).inc()
    llm_request_duration_seconds.labels(model=safe_model, tier=safe_tier).observe(
        max(0.0, float(duration_sec))
    )

    if safe_status != "success":
        return

    if prompt_tokens is None and completion_tokens is None and total_tokens is None:
        llm_token_usage_unavailable_total.labels(model=safe_model, tier=safe_tier).inc()
        return

    in_tok = max(0, int(prompt_tokens or 0))
    out_tok = max(0, int(completion_tokens or 0))
    tot_tok = max(0, int(total_tokens if total_tokens is not None else (in_tok + out_tok)))

    llm_input_tokens_total.labels(model=safe_model, tier=safe_tier).inc(in_tok)
    llm_output_tokens_total.labels(model=safe_model, tier=safe_tier).inc(out_tok)
    llm_total_tokens_total.labels(model=safe_model, tier=safe_tier).inc(tot_tok)

    pricing = VERIFIED_GROQ_PRICING_PER_1M.get(safe_model)
    if pricing is not None:
        in_price, out_price = pricing
        cost_usd = ((in_tok / 1_000_000.0) * in_price) + ((out_tok / 1_000_000.0) * out_price)
        if cost_usd > 0:
            llm_estimated_cost_usd_total.labels(model=safe_model, tier=safe_tier).inc(cost_usd)


class PrometheusMiddleware(BaseHTTPMiddleware):
    """Collect request count, duration histogram, min/max latency, and 4xx/5xx error metrics."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.url.path == "/metrics":
            return await call_next(request)

        method = request.method.upper()
        start = time.perf_counter()
        status_code = 500
        # Resolve template if matched early; re-resolve after call_next for FastAPI router paths.
        endpoint_hint = _resolve_route_template(request)
        http_requests_in_progress.labels(method=method, endpoint=endpoint_hint).inc()
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration = max(0.0, time.perf_counter() - start)
            http_requests_in_progress.labels(method=method, endpoint=endpoint_hint).dec()

            endpoint = _resolve_route_template(request)
            status_str = str(status_code)
            http_requests_total.labels(
                method=method,
                endpoint=endpoint,
                status_code=status_str,
            ).inc()
            http_request_duration_seconds.labels(
                method=method,
                endpoint=endpoint,
            ).observe(duration)
            _record_duration_bounds(method, endpoint, duration)

            if status_code >= 400:
                status_class = "5xx" if status_code >= 500 else "4xx"
                http_errors_total.labels(
                    method=method,
                    endpoint=endpoint,
                    status_class=status_class,
                    status_code=status_str,
                ).inc()

metrics_basic_auth = HTTPBasic(auto_error=False)


def verify_metrics_credentials(
    credentials: Optional[HTTPBasicCredentials] = Depends(metrics_basic_auth),
) -> None:
    settings = get_settings()

    if not settings.METRICS_USERNAME or not settings.METRICS_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Metrics authentication is not configured",
        )

    if credentials is None or not (
        secrets.compare_digest(
            credentials.username, settings.METRICS_USERNAME
        )
        and secrets.compare_digest(
            credentials.password, settings.METRICS_PASSWORD
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid metrics credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

def register_metrics(app: FastAPI) -> None:
    """Attach Prometheus middleware and expose the /metrics scrape endpoint."""
    app.add_middleware(PrometheusMiddleware)

    @app.get("/metrics", include_in_schema=False, tags=["Monitoring"])
    async def metrics_endpoint(
        _: None = Depends(verify_metrics_credentials),
    ) -> Response:
        update_system_metrics()
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )
