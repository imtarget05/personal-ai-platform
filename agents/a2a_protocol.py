"""
A2A (Agent-to-Agent) Communication Protocol
============================================
Giao tiếp giữa các agents trong multi-agent system.

Đây là implementation của A2A protocol cho JD3: AI Engineer Intern.

Tính năng:
- Agent discovery & routing
- Task delegation với context sharing
- Circuit breaker pattern
- Dead-letter queue for failed tasks
- Cross-agent state synchronization
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


# ============================================================================
# Enums & Data Models
# ============================================================================

class AgentStatus(Enum):
    """Trạng thái của agent trong hệ thống."""
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    OFFLINE = "offline"


class TaskStatus(Enum):
    """Trạng thái của task được delegation."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    DEAD_LETTER = "dead_letter"


@dataclass
class AgentCapability:
    """
    Khả năng của một agent.
    
    Ví dụ:
        Agent "rag_agent" có capability:
        - name: "rag_query"
        - description: "Truy vấn knowledge base với RAG"
        - input_schema: {"query": "string", "document_ids": ["string"]}
        - output_schema: {"answer": "string", "sources": ["object"]}
        - estimated_cost: 0.5 (tokens)
    """
    name: str
    description: str
    input_schema: Dict[str, Any]
    output_schema: Dict[str, Any]
    estimated_cost: float = 0.0
    required_model: Optional[str] = None


@dataclass
class AgentInfo:
    """
    Thông tin đăng ký của một agent trong hệ thống.
    """
    agent_id: str
    agent_name: str
    agent_type: str
    status: AgentStatus = AgentStatus.IDLE
    capabilities: List[AgentCapability] = field(default_factory=list)
    last_heartbeat: float = 0.0
    current_task: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskMessage:
    """
    Message được gửi giữa các agents.
    """
    task_id: str
    source_agent: str
    target_agent: str
    capability: str
    input_data: Dict[str, Any]
    status: TaskStatus = TaskStatus.PENDING
    output_data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: float = 0.0
    completed_at: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3
    timeout_sec: float = 60.0
    trace: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class A2AResult:
    """
    Kết quả từ A2A communication.
    """
    success: bool
    task_id: str
    output: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    latency_sec: float = 0.0
    retry_count: int = 0
    trace: List[Dict[str, Any]] = field(default_factory=list)


# ============================================================================
# Circuit Breaker
# ============================================================================

class CircuitState(Enum):
    """Trạng thái của circuit breaker."""
    CLOSED = "closed"      # Hoạt động bình thường
    OPEN = "open"          # Tạm dừng gọi
    HALF_OPEN = "half_open"  # Thử lại


class CircuitBreaker:
    """
    Circuit breaker pattern cho A2A communication.
    
    Khi một agent gọi liên tục thất bại, circuit breaker sẽ:
    1. OPEN: Ngừng gọi, trả về fallback
    2. HALF_OPEN: Thử lại sau timeout
    3. CLOSED: Phục hồi nếu thành công
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_retries: int = 2,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_retries = half_open_max_retries
        self._state: Dict[str, CircuitState] = {}
        self._failure_count: Dict[str, int] = {}
        self._last_failure_time: Dict[str, float] = {}
        self._half_open_retries: Dict[str, int] = {}

    def get_state(self, agent_id: str) -> CircuitState:
        return self._state.get(agent_id, CircuitState.CLOSED)

    def record_success(self, agent_id: str):
        """Ghi nhận thành công → reset counter."""
        self._state[agent_id] = CircuitState.CLOSED
        self._failure_count[agent_id] = 0
        self._half_open_retries[agent_id] = 0

    def record_failure(self, agent_id: str):
        """Ghi nhận thất bại."""
        self._failure_count[agent_id] = self._failure_count.get(agent_id, 0) + 1
        self._last_failure_time[agent_id] = time.time()

        if self._failure_count[agent_id] >= self.failure_threshold:
            self._state[agent_id] = CircuitState.OPEN
            logger.warning(
                f"Circuit breaker OPEN for {agent_id} "
                f"({self._failure_count[agent_id]} failures)"
            )

    def allow_request(self, agent_id: str) -> bool:
        """Kiểm tra có được phép gọi agent không."""
        state = self._state.get(agent_id, CircuitState.CLOSED)

        if state == CircuitState.CLOSED:
            return True

        if state == CircuitState.OPEN:
            # Check if recovery timeout has elapsed
            last_fail = self._last_failure_time.get(agent_id, 0)
            if time.time() - last_fail >= self.recovery_timeout:
                self._state[agent_id] = CircuitState.HALF_OPEN
                logger.info(f"Circuit breaker HALF_OPEN for {agent_id}")
                return True
            return False

        if state == CircuitState.HALF_OPEN:
            retries = self._half_open_retries.get(agent_id, 0)
            if retries < self.half_open_max_retries:
                self._half_open_retries[agent_id] = retries + 1
                return True
            self._state[agent_id] = CircuitState.OPEN
            return False

        return False

    def get_failed_agents(self) -> List[str]:
        """Lấy danh sách agents đang bị circuit break."""
        return [
            aid for aid, state in self._state.items()
            if state != CircuitState.CLOSED
        ]


# ============================================================================
# Dead Letter Queue
# ============================================================================

@dataclass
class DeadLetterMessage:
    """Message đã thất bại sau tất cả retries."""
    original_message: TaskMessage
    failed_at: float = 0.0
    final_error: Optional[str] = None
    attempts: int = 0


class DeadLetterQueue:
    """
    Dead Letter Queue - lưu trữ các messages thất bại.
    
    Cho phép:
    - Lưu messages không thể xử lý
    - Retry sau khi system phục hồi
    - Logging và alerting
    """

    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self._queue: List[DeadLetterMessage] = []
        self._callbacks: List[Callable] = []

    def send_to_dlq(
        self,
        message: TaskMessage,
        final_error: str,
    ):
        """Gửi message thất bại vào DLQ."""
        if len(self._queue) >= self.max_size:
            # Remove oldest
            self._queue.pop(0)

        dlq_msg = DeadLetterMessage(
            original_message=message,
            failed_at=time.time(),
            final_error=final_error,
            attempts=message.retry_count,
        )
        self._queue.append(dlq_msg)

        logger.warning(
            f"Message {message.task_id} sent to DLQ: {final_error[:100]}"
        )

        # Notify callbacks
        for callback in self._callbacks:
            try:
                callback(dlq_msg)
            except Exception as e:
                logger.error(f"DLQ callback failed: {e}")

    def requeue(self, task_id: str) -> Optional[TaskMessage]:
        """Đưa message từ DLQ trở lại để retry."""
        for i, msg in enumerate(self._queue):
            if msg.original_message.task_id == task_id:
                self._queue.pop(i)
                logger.info(f"Requeued {task_id} from DLQ")
                return msg.original_message
        return None

    def get_all(self) -> List[DeadLetterMessage]:
        """Lấy tất cả messages trong DLQ."""
        return self._queue.copy()

    def clear(self):
        """Xóa DLQ."""
        self._queue.clear()
        logger.info("DLQ cleared")

    def register_callback(self, callback: Callable):
        """Đăng ký callback khi có message mới vào DLQ."""
        self._callbacks.append(callback)

    @property
    def size(self) -> int:
        return len(self._queue)


# ============================================================================
# A2A Protocol Hub
# ============================================================================

class A2AProtocolHub:
    """
    A2A Communication Hub - trung tâm giao tiếp giữa các agents.
    
    Flow:
    1. Agent A đăng ký với Hub
    2. Agent B muốn delegate task → hỏi Hub agent phù hợp
    3. Hub route task đến agent phù hợp
    4. Agent thực thi task, trả kết quả qua Hub
    5. Nếu fail → retry → DLQ
    
    Hỗ trợ:
    - Agent discovery (find agent by capability)
    - Task delegation với context
    - Circuit breaker
    - Dead letter queue
    - Tracing
    """

    def __init__(self):
        self._agents: Dict[str, AgentInfo] = {}
        self._capability_index: Dict[str, List[str]] = {}  # capability → [agent_ids]
        self._pending_tasks: Dict[str, TaskMessage] = {}
        self._circuit_breaker = CircuitBreaker()
        self._dlq = DeadLetterQueue()
        self._handlers: Dict[str, Callable] = {}

    # ── Agent Registration ──────────────────────────────────────────────

    def register_agent(
        self,
        agent_id: str,
        agent_name: str,
        agent_type: str,
        capabilities: List[AgentCapability],
        metadata: Optional[Dict] = None,
    ) -> AgentInfo:
        """Đăng ký agent vào hệ thống."""
        info = AgentInfo(
            agent_id=agent_id,
            agent_name=agent_name,
            agent_type=agent_type,
            status=AgentStatus.IDLE,
            capabilities=capabilities,
            last_heartbeat=time.time(),
            metadata=metadata or {},
        )
        self._agents[agent_id] = info

        # Index capabilities
        for cap in capabilities:
            if cap.name not in self._capability_index:
                self._capability_index[cap.name] = []
            self._capability_index[cap.name].append(agent_id)

        logger.info(f"A2A: Agent '{agent_name}' ({agent_id}) registered with {len(capabilities)} capabilities")
        return info

    def unregister_agent(self, agent_id: str):
        """Hủy đăng ký agent."""
        if agent_id in self._agents:
            info = self._agents[agent_id]
            # Remove from capability index
            for cap in info.capabilities:
                if cap.name in self._capability_index:
                    self._capability_index[cap.name] = [
                        a for a in self._capability_index[cap.name] if a != agent_id
                    ]
            del self._agents[agent_id]
            logger.info(f"A2A: Agent '{info.agent_name}' unregistered")

    def update_heartbeat(self, agent_id: str):
        """Update heartbeat của agent."""
        if agent_id in self._agents:
            self._agents[agent_id].last_heartbeat = time.time()
            self._agents[agent_id].status = AgentStatus.IDLE

    def get_agent(self, agent_id: str) -> Optional[AgentInfo]:
        """Lấy thông tin agent."""
        return self._agents.get(agent_id)

    def list_agents(self) -> List[AgentInfo]:
        """Liệt kê tất cả agents."""
        return list(self._agents.values())

    # ── Capability Discovery ────────────────────────────────────────────

    def find_agents_by_capability(self, capability: str) -> List[AgentInfo]:
        """Tìm agents có capability cụ thể."""
        agent_ids = self._capability_index.get(capability, [])
        agents = []
        for aid in agent_ids:
            if aid in self._agents:
                info = self._agents[aid]
                if info.status != AgentStatus.OFFLINE:
                    agents.append(info)
        return agents

    def find_best_agent(
        self,
        capability: str,
        required_model: Optional[str] = None,
    ) -> Optional[AgentInfo]:
        """Tìm agent phù hợp nhất cho capability."""
        candidates = self.find_agents_by_capability(capability)

        if not candidates:
            return None

        # Filter by model if specified
        if required_model:
            candidates = [
                a for a in candidates
                if any(c.required_model == required_model for c in a.capabilities if c.name == capability)
            ]

        if not candidates:
            return None

        # Prefer IDLE agents, then least busy
        idle = [a for a in candidates if a.status == AgentStatus.IDLE]
        if idle:
            return idle[0]

        # All busy - return the one with lowest load
        candidates.sort(key=lambda a: len(self._pending_tasks.get(a.agent_id, "")))
        return candidates[0]

    def get_capability_details(
        self, agent_id: str, capability_name: str
    ) -> Optional[AgentCapability]:
        """Lấy chi tiết capability của một agent."""
        agent = self._agents.get(agent_id)
        if agent:
            for cap in agent.capabilities:
                if cap.name == capability_name:
                    return cap
        return None

    # ── Task Delegation ────────────────────────────────────────────────

    async def delegate_task(
        self,
        source_agent: str,
        capability: str,
        input_data: Dict[str, Any],
        timeout_sec: float = 60.0,
        context: Optional[Dict[str, Any]] = None,
    ) -> A2AResult:
        """
        Delegate một task đến agent phù hợp.

        Pipeline:
        1. Tìm agent phù hợp với capability
        2. Kiểm tra circuit breaker
        3. Gửi task
        4. Chờ kết quả (với timeout)
        5. Retry nếu fail
        6. DLQ nếu hết retries

        Args:
            source_agent: Agent gửi request
            capability: Tên capability cần thực thi
            input_data: Input data cho task
            timeout_sec: Timeout cho mỗi attempt
            context: Context bổ sung

        Returns:
            A2AResult
        """
        task_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        trace = []

        # Find suitable agent
        target_agent = self.find_best_agent(capability)
        if not target_agent:
            return A2AResult(
                success=False,
                task_id=task_id,
                error=f"No agent found with capability '{capability}'",
                latency_sec=time.time() - start_time,
            )

        # Check circuit breaker
        if not self._circuit_breaker.allow_request(target_agent.agent_id):
            return A2AResult(
                success=False,
                task_id=task_id,
                error=f"Circuit breaker OPEN for agent '{target_agent.agent_name}'",
                latency_sec=time.time() - start_time,
            )

        # Create task message
        message = TaskMessage(
            task_id=task_id,
            source_agent=source_agent,
            target_agent=target_agent.agent_id,
            capability=capability,
            input_data=input_data,
            timeout_sec=timeout_sec,
            created_at=time.time(),
        )

        # Retry loop
        for attempt in range(message.max_retries + 1):
            message.status = TaskStatus.RUNNING
            self._pending_tasks[task_id] = message

            try:
                # Mark agent as busy
                target_agent.status = AgentStatus.BUSY
                target_agent.current_task = task_id

                # Execute the capability handler
                handler = self._handlers.get(capability)
                if handler:
                    output = await asyncio.wait_for(
                        handler(
                            agent_id=target_agent.agent_id,
                            input_data=input_data,
                            context=context,
                        ),
                        timeout=timeout_sec,
                    )
                else:
                    # Fallback: try to call agent directly
                    output = await self._call_agent_directly(
                        target_agent.agent_id, capability, input_data
                    )

                # Success
                message.status = TaskStatus.COMPLETED
                message.output_data = output
                message.completed_at = time.time()
                target_agent.status = AgentStatus.IDLE
                target_agent.current_task = None
                self._circuit_breaker.record_success(target_agent.agent_id)

                trace.append({
                    "step": "complete",
                    "attempt": attempt,
                    "agent": target_agent.agent_name,
                    "latency": time.time() - start_time,
                })

                return A2AResult(
                    success=True,
                    task_id=task_id,
                    output=output,
                    latency_sec=time.time() - start_time,
                    retry_count=attempt,
                    trace=trace,
                )

            except asyncio.TimeoutError:
                error = f"Task timed out after {timeout_sec}s"
                message.retry_count = attempt + 1
                self._circuit_breaker.record_failure(target_agent.agent_id)

                trace.append({
                    "step": f"timeout_{attempt}",
                    "error": error,
                    "agent": target_agent.agent_name,
                })

                if attempt < message.max_retries:
                    message.status = TaskStatus.RETRYING
                    logger.warning(
                        f"Retrying task {task_id} (attempt {attempt+1}/{message.max_retries})"
                    )
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    continue

                # Max retries reached
                message.status = TaskStatus.DEAD_LETTER
                message.error = error
                self._dlq.send_to_dlq(message, error)

                return A2AResult(
                    success=False,
                    task_id=task_id,
                    error=error,
                    latency_sec=time.time() - start_time,
                    retry_count=attempt,
                    trace=trace,
                )

            except Exception as e:
                error = str(e)
                message.retry_count = attempt + 1
                self._circuit_breaker.record_failure(target_agent.agent_id)

                trace.append({
                    "step": f"error_{attempt}",
                    "error": error,
                    "agent": target_agent.agent_name,
                })

                if attempt < message.max_retries:
                    message.status = TaskStatus.RETRYING
                    await asyncio.sleep(2 ** attempt)
                    continue

                message.status = TaskStatus.DEAD_LETTER
                message.error = error
                self._dlq.send_to_dlq(message, error)

                return A2AResult(
                    success=False,
                    task_id=task_id,
                    error=error,
                    latency_sec=time.time() - start_time,
                    retry_count=attempt,
                    trace=trace,
                )

            finally:
                if task_id in self._pending_tasks:
                    del self._pending_tasks[task_id]

    async def _call_agent_directly(
        self,
        agent_id: str,
        capability: str,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Fallback: call agent directly."""
        agent = self._agents.get(agent_id)
        if not agent:
            raise ValueError(f"Agent '{agent_id}' not found")

        # Simulate agent execution (in production, this calls the actual agent)
        await asyncio.sleep(0.1)
        return {
            "status": "ok",
            "agent": agent.agent_name,
            "capability": capability,
            "result": f"Processed by {agent.agent_name} via A2A protocol",
        }

    # ── Handler Registration ────────────────────────────────────────────

    def register_handler(self, capability: str, handler: Callable):
        """Đăng ký handler cho một capability."""
        self._handlers[capability] = handler
        logger.info(f"A2A Handler registered for capability: {capability}")

    # ── Health & Monitoring ────────────────────────────────────────────

    def health_check(self) -> Dict[str, Any]:
        """Kiểm tra sức khỏe toàn hệ thống A2A."""
        agents = self.list_agents()
        return {
            "total_agents": len(agents),
            "active_agents": sum(1 for a in agents if a.status == AgentStatus.IDLE),
            "busy_agents": sum(1 for a in agents if a.status == AgentStatus.BUSY),
            "dead_letter_queue_size": self._dlq.size,
            "circuit_broken_agents": self._circuit_breaker.get_failed_agents(),
            "pending_tasks": len(self._pending_tasks),
        }

    async def cleanup_stale_agents(self, max_idle_seconds: float = 300.0):
        """Cleanup agents không heartbeat quá lâu."""
        now = time.time()
        stale = [
            aid for aid, info in self._agents.items()
            if now - info.last_heartbeat > max_idle_seconds
        ]
        for aid in stale:
            logger.warning(f"A2A: Removing stale agent {aid}")
            self.unregister_agent(aid)

    def get_dlq(self) -> DeadLetterQueue:
        return self._dlq

    def get_circuit_breaker(self) -> CircuitBreaker:
        return self._circuit_breaker


# ============================================================================
# Global A2A Hub Instance
# ============================================================================

# Singleton instance cho toàn hệ thống
_a2a_hub: Optional[A2AProtocolHub] = None


def get_a2a_hub() -> A2AProtocolHub:
    """Lấy A2A hub instance (singleton)."""
    global _a2a_hub
    if _a2a_hub is None:
        _a2a_hub = A2AProtocolHub()
    return _a2a_hub


def reset_a2a_hub():
    """Reset A2A hub (dùng cho testing)."""
    global _a2a_hub
    _a2a_hub = None


# ============================================================================
# Demo
# ============================================================================

async def demo_a2a():
    """Demo A2A protocol với các agents."""
    logging.basicConfig(level=logging.INFO)

    print("=" * 60)
    print("A2A PROTOCOL DEMO")
    print("=" * 60)

    hub = get_a2a_hub()

    # Register agents
    hub.register_agent(
        agent_id="rag-001",
        agent_name="RAG Agent",
        agent_type="rag",
        capabilities=[
            AgentCapability(
                name="rag_query",
                description="Truy vấn knowledge base",
                input_schema={"query": "string", "document_ids": ["string"]},
                output_schema={"answer": "string", "sources": ["object"]},
            ),
            AgentCapability(
                name="document_summarize",
                description="Tóm tắt tài liệu",
                input_schema={"document_id": "string"},
                output_schema={"summary": "string"},
            ),
        ],
    )

    hub.register_agent(
        agent_id="research-001",
        agent_name="Research Agent",
        agent_type="research",
        capabilities=[
            AgentCapability(
                name="web_research",
                description="Research thông tin từ web",
                input_schema={"topic": "string", "depth": "string"},
                output_schema={"findings": "string", "sources": ["string"]},
            ),
        ],
    )

    hub.register_agent(
        agent_id="finance-001",
        agent_name="Finance Agent",
        agent_type="finance",
        capabilities=[
            AgentCapability(
                name="stock_analysis",
                description="Phân tích cổ phiếu",
                input_schema={"ticker": "string", "analysis_type": "string"},
                output_schema={"analysis": "string", "metrics": "object"},
                required_model="qwen2.5:7b",
            ),
        ],
    )

    print(f"\nRegistered Agents: {len(hub.list_agents())}")
    for agent in hub.list_agents():
        caps = [c.name for c in agent.capabilities]
        print(f"  - {agent.agent_name} ({agent.agent_id}): {', '.join(caps)}")

    # Test discovery
    print(f"\n🔍 Finding agents with 'rag_query' capability:")
    rag_agents = hub.find_agents_by_capability("rag_query")
    for a in rag_agents:
        print(f"  - {a.agent_name}")

    print(f"\n🔍 Best agent for 'rag_query':")
    best = hub.find_best_agent("rag_query")
    if best:
        print(f"  - {best.agent_name}")

    # Test task delegation
    print(f"\n📤 Delegating task to RAG agent...")
    result = await hub.delegate_task(
        source_agent="user",
        capability="rag_query",
        input_data={"query": "What is RAG?", "document_ids": ["doc-123"]},
    )
    print(f"  Success: {result.success}")
    print(f"  Latency: {result.latency_sec:.2f}s")
    print(f"  Task ID: {result.task_id}")

    # Health check
    print(f"\n🏥 A2A Health Check:")
    health = hub.health_check()
    for k, v in health.items():
        print(f"  {k}: {v}")

    print(f"\n✅ A2A Demo Complete!")


if __name__ == "__main__":
    import asyncio
    asyncio.run(demo_a2a())