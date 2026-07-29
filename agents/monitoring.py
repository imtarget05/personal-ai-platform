"""Prometheus metrics for n8n bridge and workflow executions."""
from __future__ import annotations

try:
    from prometheus_client import Counter, Histogram, Gauge

    # Workflow execution metrics
    n8n_executions_total = Counter(
        "n8n_executions_total",
        "Total n8n workflow executions",
        ["status", "workflow_id"],
    )

    n8n_execution_duration_seconds = Histogram(
        "n8n_execution_duration_seconds",
        "n8n workflow execution duration",
        ["workflow_id"],
        buckets=(1, 5, 10, 30, 60, 120, 300, 600),
    )

    # Callback metrics
    n8n_callback_total = Counter(
        "n8n_callback_total",
        "Total n8n AI callback invocations",
        ["action", "status"],
    )

    n8n_callback_duration_seconds = Histogram(
        "n8n_callback_duration_seconds",
        "AI callback duration",
        ["action"],
        buckets=(1, 2, 5, 10, 30, 60, 120),
    )

    # Template matching metrics
    n8n_template_match_total = Counter(
        "n8n_template_match_total",
        "Template match results",
        ["strategy", "template_id"],
    )

    # Bridge health metrics
    n8n_bridge_status = Gauge(
        "n8n_bridge_status",
        "N8N bridge connection state (1=connected, 0=disconnected)",
    )

    n8n_circuit_breaker_state = Gauge(
        "n8n_circuit_breaker_state",
        "Circuit breaker state (0=closed, 1=open, 2=half-open)",
    )

    PROMETHEUS_AVAILABLE = True

except ImportError:
    PROMETHEUS_AVAILABLE = False
    print("[monitoring] prometheus_client not installed — metrics disabled")
