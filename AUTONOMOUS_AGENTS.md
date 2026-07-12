# 🤖 Autonomous Agent System

Hệ thống agent tự hành chạy 24/7, tự tạo mục tiêu, tự lên kế hoạch, tự thực thi và tự giám sát.

## Kiến trúc

```
┌─────────────────────────────────────────────────────────────┐
│  AutonomousEngine                                            │
│  - Đăng ký goals                                             │
│  - Tạo tasks từ goals                                        │
│  - Dispatch vào TaskScheduler                                │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│  TaskScheduler                                               │
│  - Priority queue (CRITICAL/HIGH/MEDIUM/LOW)                 │
│  - Retry with exponential backoff                            │
│  - Repeating tasks với interval                              │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│  AutonomousLifecycle                                         │
│  - Run loop với tick interval                                │
│  - Pause/resume goals                                        │
│  - Graceful shutdown (SIGINT/SIGTERM)                        │
│  - Health monitoring                                         │
└────────────────────────┬────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│  Orchestrator + Agents (22+)                                 │
│  - Intent classification                                     │
│  - Task planning                                             │
│  - Parallel execution                                        │
│  - Result aggregation                                        │
└─────────────────────────────────────────────────────────────┘
```

## Cách chạy

```bash
# Chạy toàn bộ hệ thống
make agent-daemon

# Hoặc chạy với các goals cụ thể
python scripts/agent_daemon.py content_auto social_auto health_auto

# Tùy chỉnh tick interval (mặc định 5s)
python scripts/agent_daemon.py --tick 10
```

## API Endpoints

Gateway sẽ expose các endpoints để quản lý autonomous system:

```
POST /api/v1/autonomous/start          - Start tất cả goals
POST /api/v1/autonomous/stop           - Stop hệ thống
GET  /api/v1/autonomous/status         - Xem status
POST /api/v1/autonomous/goals/{id}/pause  - Tạm dừng goal
POST /api/v1/autonomous/goals/{id}/resume - Tiếp tục goal
```

## Goals mặc định

| Goal | Frequency | Mô tả |
|------|-----------|-------|
| `content_auto` | 1 giờ | Tự động viết blog/social |
| `research_auto` | 2 giờ | Tự động research chủ đề |
| `social_auto` | 6 giờ | Tự động đăng social |
| `health_auto` | 1 phút | Kiểm tra services |
| `news_auto` | 4 giờ | Tóm tắt tin tức |
| `code_review_auto` | 1 ngày | Review code |
| `backup_policy_auto` | 1 ngày | Kiểm tra backup |

## Monitoring

- **Prometheus metrics** tại `/metrics`
- **Logs** cấu trúc với `timestamp/level/name/message`
- **Health snapshot** mỗi 12 ticks

## Thêm goal mới

```python
from agents.autonomous_engine import Goal, TaskPriority
from agents.task_scheduler import ScheduledTask

async def my_custom_cycle() -> Dict[str, Any]:
    from agents.orchestrator import get_orchestrator
    orch = get_orchestrator()
    result = await orch.handle("Your prompt here")
    return {"success": result.success}

goal = Goal(
    id="my_custom_goal",
    name="My Custom Goal",
    description="Mô tả",
    priority=TaskPriority.MEDIUM,
    interval_sec=3600.0,
    metadata={"kind": "custom"},
)

# Đăng ký vào engine
engine.register_goal(goal)
await engine.start_goal("my_custom_goal")