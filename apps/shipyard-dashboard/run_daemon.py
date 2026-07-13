#!/usr/bin/env python3
"""Double-fork daemon launcher so the Shipyard FastAPI survives the shell."""
import os, sys, subprocess

APP = "/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform/apps/shipyard-dashboard"
env = dict(os.environ,
    LANES_ROOT="/tmp/shipyard-lanes",
    SOURCE_REPO="/Users/mainguyenbinhtan/Downloads/Project/personal-ai-platform",
    PORT="8091")

pid = os.fork()
if pid > 0:
    sys.exit(0)            # parent exits -> reparented grandchild detaches
os.setsid()
pid = os.fork()
if pid > 0:
    sys.exit(0)
os.chdir(APP)
sys.stdout = open("/tmp/shipyard-fastapi.log", "a")
sys.stderr = sys.stdout
sys.stdin = open(os.devnull)
subprocess.run([sys.executable, "server.py"], env=env)
