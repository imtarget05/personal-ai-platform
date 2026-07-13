# Shipyard Integration — Deploy Guide

## Đã tích hợp (tuần tự 1 → 3)

1. **Clone gốc**: `apps/shipyard-full/` — repo gốc từ github.com/minhduc2803/shipyard
2. **FastAPI clone**: `apps/shipyard-dashboard/server.py` — port toàn bộ API + UI
3. **Automation**: `apps/shipyard-dashboard/automation.py` — `/ship-feature` pipeline
4. **Chat integration**: tab Lanes + lệnh `/ship <feature>` trong chat
5. **CI**: `apps/shipyard-dashboard/ci-template/lane-ci.yml` — GitHub Actions workflow template

## Cách chạy local

```bash
# Terminal 1 — Chat UI
python3 -m http.server 3000
# Mở http://localhost:3000

# Terminal 2 — Shipyard Full (React gốc, cho đối chiếu UI)
cd apps/shipyard-full/dashboard
npm install && npm run build && node server/index.js 8090

# Terminal 3 — Shipyard FastAPI clone (logic + UI chính)
cd apps/shipyard-dashboard
python3 run_daemon.py
# Hoặc: LANES_ROOT=/tmp/shipyard-lanes SOURCE_REPO=/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform python3 server.py
# Mở http://localhost:8091

# Trong chat (3000): bấm Dashboard → tab Lanes
# Hoặc gõ: /ship add dark mode toggle to settings
```

## Docker Compose (production)

```bash
make stack-shipyard
# Hoặc: docker compose up -d --profile shipyard
# Port: 8091 (FastAPI clone)
```

## GitHub Actions CI

Mỗi lane được tạo bởi `/ship-feature` sẽ có `.github/workflows/lane-ci.yml` (đã inject).

Trigger: push branch `feat/lane*` → CI chạy pytest → report status.

Lưu ý: cần cấp quyền `Contents: read/write` cho repo, và bật Actions trong Settings.

## Cleanup nếu cần

```bash
# Xóa lanes đã tạo
rm -rf /tmp/shipyard-lanes
rm -f apps/shipyard-full/state/lane*.json
# Xóa daemon
lsof -ti:8091 | xargs -r kill
```

## Files quan trọng

- `apps/shipyard-dashboard/server.py` — FastAPI clone (API + serve UI)
- `apps/shipyard-dashboard/automation.py` — ship-feature pipeline
- `apps/shipyard-dashboard/ci-template/lane-ci.yml` — CI workflow template
- `apps/shipyard-dashboard/run_daemon.py` — daemon launcher cho 8091
- `apps/shipyard-full/` — repo gốc
- `docker-compose.yml` — profile `shipyard`
- `Makefile` — target `stack-shipyard`
- `apps/chat-ui/public/index.html` — chat + dashboard + `/ship` command
