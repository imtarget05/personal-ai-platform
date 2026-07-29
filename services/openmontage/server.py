import logging
import sys
import uuid
from datetime import datetime

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="OpenMontage Video API")

# In-memory job store (replace with Redis/DB in production)
jobs: dict = {}


class VideoCreateRequest(BaseModel):
    topic: str
    duration: int = 60
    style: str = "explainer"
    language: str = "en"
    voice: str = "default"


class VideoJobResponse(BaseModel):
    job_id: str
    status: str
    output_url: str
    progress: int


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/video/create", response_model=VideoJobResponse)
async def create_video(request: VideoCreateRequest):
    job_id = str(uuid.uuid4())
    logger.info("Creating video job: topic=%s, duration=%ds", request.topic, request.duration)

    jobs[job_id] = {
        "job_id": job_id,
        "topic": request.topic,
        "duration": request.duration,
        "style": request.style,
        "language": request.language,
        "voice": request.voice,
        "status": "PENDING",
        "output_url": "",
        "progress": 0,
        "created_at": datetime.utcnow().isoformat(),
    }

    # Try to use OpenMontage's actual pipeline if available
    try:
        # OpenMontage is installed from the cloned repo
        # The actual pipeline would be triggered here
        logger.info("OpenMontage pipeline would process: %s", request.topic)
        jobs[job_id]["status"] = "RESEARCHING"
        jobs[job_id]["progress"] = 10
    except Exception as e:
        logger.warning("OpenMontage pipeline not available, using stub: %s", e)

    return VideoJobResponse(
        job_id=job_id,
        status=jobs[job_id]["status"],
        output_url="",
        progress=jobs[job_id]["progress"],
    )


@app.get("/api/video/jobs/{job_id}", response_model=VideoJobResponse)
async def get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return VideoJobResponse(
            job_id=job_id,
            status="NOT_FOUND",
            output_url="",
            progress=0,
        )

    return VideoJobResponse(
        job_id=job["job_id"],
        status=job["status"],
        output_url=job["output_url"],
        progress=job["progress"],
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)