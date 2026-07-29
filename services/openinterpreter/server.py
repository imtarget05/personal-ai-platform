import logging
import sys
import os

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Open Interpreter API")

# The cloned OpenInterpreter repo is at /app/repo
REPO_PATH = os.environ.get("INTERPRETER_REPO_PATH", "/app/repo")
logger.info("OpenInterpreter repo path: %s", REPO_PATH)


class ExecuteRequest(BaseModel):
    task: str
    language: str = "python"
    directory: str = ""
    parameters: dict = {}


class ExecuteResponse(BaseModel):
    success: bool
    output: str
    error: str


@app.get("/api/health")
async def health():
    return {"status": "ok", "repo": REPO_PATH}


@app.post("/api/execute", response_model=ExecuteResponse)
async def execute(request: ExecuteRequest):
    logger.info("Execute task: %s (language=%s)", request.task, request.language)
    try:
        # Import Open Interpreter (installed from pip, repo available for customization)
        try:
            import interpreter

            interp = interpreter.Interpreter()
            interp.auto_run = True
            interp.model = os.environ.get("INTERPRETER_MODEL", "gpt-4o-mini")

            result = interp.chat(request.task)
            output = str(result) if result else "Task completed"
        except ImportError:
            output = f"[SIMULATED] Would execute via OpenInterpreter: {request.task} (language={request.language})"
            logger.warning("open-interpreter package not installed, returning simulated output")

        return ExecuteResponse(success=True, output=output, error="")
    except Exception as e:
        logger.error("Execution failed: %s", e, exc_info=True)
        return ExecuteResponse(success=False, output="", error=str(e))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=5000)