import time
import uuid
from typing import List, Dict, Any

from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse

from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST

EMAIL = "24f2007613@ds.study.iitm.ac.in"

app = FastAPI()

# Global startup time for uptime_s
START_TIME = time.time()

# Prometheus counter: total HTTP requests to any endpoint
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
)

# In-memory log buffer (simple ring buffer)
LOG_BUFFER: List[Dict[str, Any]] = []
LOG_BUFFER_MAX = 1000


def add_log_entry(
    level: str,
    path: str,
    request_id: str,
) -> None:
    entry = {
        "level": level,
        "ts": time.time(),  # seconds since epoch, float
        "path": path,
        "request_id": request_id,
    }
    LOG_BUFFER.append(entry)
    # Keep only the last LOG_BUFFER_MAX entries
    if len(LOG_BUFFER) > LOG_BUFFER_MAX:
        del LOG_BUFFER[: len(LOG_BUFFER) - LOG_BUFFER_MAX]


# Middleware: count requests and attach request_id
@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    # Increment Prometheus counter for every incoming request
    http_requests_total.inc()

    # Generate a request_id (UUID)
    request_id = str(uuid.uuid4())

    # Call downstream
    response: Response = await call_next(request)

    # Attach request_id header
    response.headers["X-Request-ID"] = request_id

    # Log basic request info
    add_log_entry(
        level="info",
        path=request.url.path,
        request_id=request_id,
    )

    return response


# ===== GET /work?n=K =====
@app.get("/work")
async def do_work(n: int = 1):
    if n < 0:
        raise HTTPException(status_code=400, detail="n must be non-negative")

    # Simulate K units of work by a simple loop
    total = 0
    for i in range(n):
        total += i

    return {"email": EMAIL, "done": n}


# ===== GET /metrics =====
@app.get("/metrics")
async def metrics():
    # Return Prometheus text format
    data = generate_latest()
    return PlainTextResponse(
        content=data.decode("utf-8"),
        media_type=CONTENT_TYPE_LATEST,
    )


# ===== GET /healthz =====
@app.get("/healthz")
async def healthz():
    uptime_s = time.time() - START_TIME
    return {
        "status": "ok",
        "uptime_s": float(f"{uptime_s:.6f}"),
    }


# ===== GET /logs/tail?limit=N =====
@app.get("/logs/tail")
async def logs_tail(limit: int = 10):
    if limit <= 0:
        raise HTTPException(status_code=400, detail="limit must be positive")

    # Take the last N entries
    tail = LOG_BUFFER[-limit:]

    # Ensure each entry has level, ts, path, request_id
    return JSONResponse(content=tail)