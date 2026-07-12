"""Prometheus metrics for Ragas evaluation scores."""

from prometheus_client import Gauge

# Define gauges for each Ragas metric
ANSWER_RELEVANCY_GAUGE = Gauge(
    "ragas_answer_relevancy_score",
    "Answer relevancy score from Ragas evaluation",
)

FAITHFULNESS_GAUGE = Gauge(
    "ragas_faithfulness_score",
    "Faithfulness score from Ragas evaluation",
)

CONTEXT_PRECISION_GAUGE = Gauge(
    "ragas_context_precision_score",
    "Context precision score from Ragas evaluation",
)

# Optional: timestamp gauge to track last evaluation run
EVALUATION_TIMESTAMP_GAUGE = Gauge(
    "ragas_evaluation_timestamp",
    "Unix timestamp of the last Ragas evaluation run",
)


def update_metrics(scores: dict) -> None:
    """Update Prometheus gauges with the provided Ragas scores."""
    if not scores:
        return

    if "answer_relevancy" in scores:
        ANSWER_RELEVANCY_GAUGE.set(scores["answer_relevancy"])
    if "faithfulness" in scores:
        FAITHFULNESS_GAUGE.set(scores["faithfulness"])
    if "context_precision" in scores:
        CONTEXT_PRECISION_GAUGE.set(scores["context_precision"])

    # Record current time as Unix timestamp
    import time

    EVALUATION_TIMESTAMP_GAUGE.set(int(time.time()))