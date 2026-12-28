
"""Unit and integration tests for Prometheus monitoring instrumentation."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.metrics import (
    llm_estimated_cost_usd_total,
    llm_input_tokens_total,
    llm_output_tokens_total,
    llm_requests_total,
    llm_token_usage_unavailable_total,
    llm_total_tokens_total,
    rag_documents_retrieved,
    rag_retrieval_duration_seconds,
    rag_retrieval_relevance_score,
    rag_retrieval_total,
    record_llm_call,
    record_rag_retrieval,
)
from app.main import app


def _read_metric_value(counter_or_gauge, labels: dict) -> float:
    return float(counter_or_gauge.labels(**labels)._value.get())


def test_metrics_endpoint_exposes_prometheus_format_and_system_gauges(
    monkeypatch,
) -> None:
    client = TestClient(app)
    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200

    # Trigger a 404 to confirm unmatched high-cardinality paths collapse safely
    not_found_resp = client.get("/api/v1/does-not-exist/1234567890abcdef")
    assert not_found_resp.status_code == 404

    # Configure test-only metrics credentials
    monkeypatch.setattr(
        "app.core.metrics.get_settings",
        lambda: SimpleNamespace(
            METRICS_USERNAME="metrics-test",
            METRICS_PASSWORD="test-secret",
        ),
    )

    metrics_resp = client.get(
        "/metrics",
        auth=("metrics-test", "test-secret"),
    )
    assert metrics_resp.status_code == 200
    body = metrics_resp.text

    assert "http_requests_total" in body
    assert "http_request_duration_seconds_bucket" in body
    assert "http_request_duration_min_seconds" in body
    assert "http_request_duration_max_seconds" in body
    assert "http_errors_total" in body
    assert "process_cpu_percent" in body
    assert "process_memory_bytes" in body
    assert "system_memory_percent" in body

    # High-cardinality raw IDs must never appear as endpoint labels
    assert "1234567890abcdef" not in body
    assert 'endpoint="unmatched"' in body

    # Ensure no secrets leak
    assert "GROQ_API_KEY" not in body
    assert "MONGODB_URI" not in body


def test_metrics_endpoint_rejects_invalid_credentials(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.core.metrics.get_settings",
        lambda: SimpleNamespace(
            METRICS_USERNAME="metrics-test",
            METRICS_PASSWORD="test-secret",
        ),
    )

    client = TestClient(app)

    response = client.get(
        "/metrics",
        auth=("wrong-user", "wrong-password"),
    )

    assert response.status_code == 401


def test_metrics_endpoint_fails_closed_without_configuration(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.core.metrics.get_settings",
        lambda: SimpleNamespace(
            METRICS_USERNAME="",
            METRICS_PASSWORD="",
        ),
    )

    client = TestClient(app)
    response = client.get("/metrics")

    assert response.status_code == 503


def test_rag_metrics_record_success_and_failure() -> None:
    before_ok = _read_metric_value(
        rag_retrieval_total, {"mode": "faiss", "status": "success"}
    )
    before_fail = _read_metric_value(
        rag_retrieval_total, {"mode": "faiss", "status": "failure"}
    )
    before_docs = rag_documents_retrieved.labels(mode="faiss")._sum.get()
    before_rel = rag_retrieval_relevance_score.labels(mode="faiss")._sum.get()
    before_dur = rag_retrieval_duration_seconds.labels(mode="faiss")._sum.get()

    record_rag_retrieval(
        mode="faiss",
        status="success",
        duration_sec=0.042,
        num_docs=7,
        mean_score=0.73,
    )
    record_rag_retrieval(
        mode="faiss",
        status="failure",
        duration_sec=0.015,
    )

    assert _read_metric_value(
        rag_retrieval_total, {"mode": "faiss", "status": "success"}
    ) == before_ok + 1

    assert _read_metric_value(
        rag_retrieval_total, {"mode": "faiss", "status": "failure"}
    ) == before_fail + 1

    assert rag_documents_retrieved.labels(mode="faiss")._sum.get() == pytest.approx(
        before_docs + 7
    )
    assert rag_retrieval_relevance_score.labels(mode="faiss")._sum.get() == pytest.approx(
        before_rel + 0.73
    )
    assert rag_retrieval_duration_seconds.labels(mode="faiss")._sum.get() == pytest.approx(
        before_dur + 0.057
    )


def test_llm_metrics_record_actual_tokens_and_verified_cost() -> None:
    model = "openai/gpt-oss-120b"
    tier = "primary"
    labels = {"model": model, "tier": tier}

    before_req = _read_metric_value(
        llm_requests_total, {**labels, "status": "success"}
    )
    before_in = _read_metric_value(llm_input_tokens_total, labels)
    before_out = _read_metric_value(llm_output_tokens_total, labels)
    before_tot = _read_metric_value(llm_total_tokens_total, labels)
    before_cost = _read_metric_value(llm_estimated_cost_usd_total, labels)

    record_llm_call(
        model=model,
        tier=tier,
        status="success",
        duration_sec=1.2,
        prompt_tokens=1000,
        completion_tokens=500,
        total_tokens=1500,
    )

    expected_cost = (1000 / 1_000_000.0) * 0.33 + (
        500 / 1_000_000.0
    ) * 0.71

    assert _read_metric_value(
        llm_requests_total, {**labels, "status": "success"}
    ) == before_req + 1

    assert _read_metric_value(llm_input_tokens_total, labels) == before_in + 1000
    assert _read_metric_value(llm_output_tokens_total, labels) == before_out + 500
    assert _read_metric_value(llm_total_tokens_total, labels) == before_tot + 1500

    assert _read_metric_value(
        llm_estimated_cost_usd_total, labels
    ) == pytest.approx(before_cost + expected_cost)


def test_llm_metrics_flag_unavailable_token_usage() -> None:
    model = "openai/gpt-oss-20b"
    tier = "fast"

    before = _read_metric_value(
        llm_token_usage_unavailable_total,
        {"model": model, "tier": tier},
    )

    record_llm_call(
        model=model,
        tier=tier,
        status="success",
        duration_sec=0.4,
        prompt_tokens=None,
        completion_tokens=None,
        total_tokens=None,
    )

    assert _read_metric_value(
        llm_token_usage_unavailable_total,
        {"model": model, "tier": tier},
    ) == before + 1


@pytest.mark.asyncio
async def test_groq_client_emits_real_usage_metrics() -> None:
    from app.ai.groq_client import GroqLLMClient

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content='{"ok": true}')
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=200,
            completion_tokens=100,
            total_tokens=300,
        ),
    )

    fake_client = MagicMock()
    fake_client.chat.completions.create = AsyncMock(
        return_value=fake_response
    )

    groq = GroqLLMClient()
    labels = {"model": "openai/gpt-oss-20b", "tier": "fast"}

    before_in = _read_metric_value(llm_input_tokens_total, labels)
    before_out = _read_metric_value(llm_output_tokens_total, labels)

    with patch.object(groq, "_get_client", return_value=fake_client):
        content, model = await groq.complete_json(
            system_prompt="Return JSON",
            user_prompt="Test",
            use_fast_model=True,
        )

    assert content == '{"ok": true}'
    assert model == "openai/gpt-oss-20b"

    assert _read_metric_value(llm_input_tokens_total, labels) == before_in + 200
    assert _read_metric_value(llm_output_tokens_total, labels) == before_out + 100


def test_grafana_dashboard_json_is_valid() -> None:
    dash_path = (
        Path(__file__).resolve().parents[2]
        / "monitoring"
        / "grafana"
        / "dashboards"
        / "ai_music_dashboard.json"
    )

    data = json.loads(dash_path.read_text(encoding="utf-8"))

    assert data["title"] == "AI Music Mood Composer – System Monitoring Dashboard"
    assert data["style"] == "dark"

    panels = data["panels"]
    titles = [panel["title"] for panel in panels]

    assert "1. API Performance" in titles
    assert "2. Response Time Analytics" in titles
    assert "3. Error Monitoring" in titles
    assert "4. System Resource Utilization" in titles
    assert "5. RAG Performance Analytics" in titles
    assert "6. LLM Token Consumption & Cost" in titles
