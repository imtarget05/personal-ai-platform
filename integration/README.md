# Integration Bridges

Bridges connect standalone apps (Hermes, Harness) to the Personal AI Platform.

## Hermes Bridge (`bridge.py`)
- Python bridge using Kafka
- Send tasks → `orchestrator.tasks` topic
- Consume results ← `orchestrator.results` topic

## Harness Bridge (`bridge.ts`)
- TypeScript bridge using Kafka + RabbitMQ
- Dual transport: Kafka primary, RabbitMQ fallback
- Send tasks → `orchestrator.tasks`
- Consume results ← `orchestrator.results`

## Usage

```python
from integration.bridge import HermesBridge
bridge = HermesBridge()
bridge.send_task({"intent": "research", "prompt": "AI Agents"})
```

```typescript
import { HarnessBridge } from './bridge';
const bridge = new HarnessBridge();
await bridge.connect();
await bridge.forwardToOrchestrator({ intent: 'code', prompt: 'Write Python' });
```
