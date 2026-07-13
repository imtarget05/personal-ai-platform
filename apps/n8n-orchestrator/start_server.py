#!/usr/bin/env python3
"""Start n8n-orchestrator server with proper environment."""
import subprocess
import sys
import os
import time

os.chdir("/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform/apps/n8n-orchestrator")
os.environ["WORKFLOW_DB_PATH"] = "database/workflows.db"

print("🚀 Starting N8N Orchestrator API Server...")
proc = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "api_server:app", "--host", "127.0.0.1", "--port", "8000"],
    stdout=open("/tmp/n8n-api.log", "w"),
    stderr=subprocess.STDOUT,
)

print(f"PID: {proc.pid}")
time.sleep(3)

# Test connection
import urllib.request
try:
    with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5) as resp:
        print(f"✅ Health check: {resp.read().decode()}")
except Exception as e:
    print(f"❌ Connection failed: {e}")
    print("Log tail:")
    with open("/tmp/n8n-api.log") as f:
        lines = f.readlines()
        for line in lines[-10:]:
            print("  ", line.rstrip())