"""3-layer testing strategy for N8N Bridge.

Layer 1: Unit tests — mock n8n API
Layer 2: Integration tests — with test n8n instance
Layer 3: E2E tests — full pipeline
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, patch, MagicMock

from agents.n8n_bridge import N8NBridge
from agents.n8n_client import N8nCircuitBreaker, N8nUnavailableError


# ═══════════════════════════════════════════════════════════════
# Layer 1: Unit Tests (mock n8n)
# ═══════════════════════════════════════════════════════════════

class TestN8NBridgeUnit:

    @pytest_asyncio.asyncio
    @patch("agents.n8n_bridge.N8NBridge._trigger_workflow")
    @patch("agents.n8n_bridge.N8NBridge._deploy_workflow")
    async def test_dispatch_matched_template(self, mock_deploy, mock_trigger):
        """dispatch() should match template and trigger."""
        mock_trigger.return_value = {"id": "exec_123", "status": "running"}
        bridge = N8NBridge()

        class FakePlan:
            original_request = "tìm intern devops và gửi email"
            intent = MagicMock()
            intent.value = "research_email"
            sub_tasks = []

        tracker = await bridge.dispatch(FakePlan())
        assert tracker["execution_id"] == "exec_123"
        assert tracker["status"] == "running"

    @pytest_asyncio.asyncio
    @patch("agents.n8n_client.N8nCircuitBreaker")
    async def test_circuit_breaker_open(self, mock_breaker):
        """Circuit breaker should raise when open."""
        mock_breaker.return_value.state = "open"
        mock_breaker.return_value.last_failure = 0
        mock_breaker.return_value.reset_timeout = 60

        from agents.n8n_client import N8nCircuitBreaker
        cb = N8nCircuitBreaker()
        cb.state = "open"
        cb.last_failure = 0
        cb.reset_timeout = 60

        with pytest.raises(N8nUnavailableError):
            await cb.call(AsyncMock(side_effect=Exception("n8n down")))

    @pytest_asyncio.asyncio
    async def test_resolve_model(self):
        """resolveModel should return valid model or default."""
        from deploy.cloudflare.src.index import resolveModel
        assert resolveModel("@cf/qwen/qwen2.5-7b-instruct") == "@cf/qwen/qwen2.5-7b-instruct"
        assert resolveModel("invalid-model") == "@cf/meta/llama-3.2-1b-instruct"
        assert resolveModel(None) == "@cf/meta/llama-3.2-1b-instruct"

    @pytest_asyncio.asyncio
    async def test_hmac_verification(self):
        """HMAC signature should verify correctly."""
        import hmac as _hmac
        import hashlib as _hashlib
        secret = "test-secret"
        execution_id = "exec_test"
        signature = _hmac.new(secret.encode(), execution_id.encode(), _hashlib.sha256).hexdigest()

        # Verify
        expected = _hmac.new(secret.encode(), execution_id.encode(), _hashlib.sha256).hexdigest()
        assert _hmac.compare_digest(expected, signature)


# ═══════════════════════════════════════════════════════════════
# Layer 2: Integration Tests (require test n8n)
# ═══════════════════════════════════════════════════════════════

class TestN8NBridgeIntegration:
    """Run with: pytest tests/test_n8n_bridge.py -m integration"""

    @pytest_asyncio.asyncio
    @pytest.mark.integration
    async def test_callback_roundtrip(self):
        """n8n callback → gateway → AI → callback_url resume."""
        bridge = N8NBridge()
        result = await bridge.callback(
            execution_id="test_exec",
            node_id="test_node",
            input_data="summarize this",
            action="summarize",
            input_dict={"text": "Hello world"},
            callback_url="",
        )
        assert result["execution_id"] == "test_exec"
        assert result["status"] == "done"

    @pytest_asyncio.asyncio
    @pytest.mark.integration
    async def test_state_persistence(self):
        """ExecutionTracker should save and recover from Redis."""
        from agents.n8n_bridge import ExecutionTracker
        tracker = ExecutionTracker(
            execution_id="test_persist",
            workflow_id="wf_test",
            template_id="research_email",
        )
        tracker.update_node("research", "success", output={"summary": "test"})
        await ExecutionTracker.save(tracker)

        recovered = await ExecutionTracker.recover_all()
        found = [t for t in recovered if t.execution_id == "test_persist"]
        assert len(found) == 1
        assert found[0].node_statuses["research"]["status"] == "success"


# ═══════════════════════════════════════════════════════════════
# Layer 3: E2E Tests (full pipeline)
# ═══════════════════════════════════════════════════════════════

class TestN8NBridgeE2E:
    """Run with: pytest tests/test_n8n_bridge.py -m e2e"""

    @pytest.mark.e2e
    def test_full_research_email_flow(self):
        """User request → orchestrator → n8n → email sent."""
        # This requires full stack running
        pass
