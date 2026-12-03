"""FastAPI application entrypoint for N01 Web Platform."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import defaultdict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.routes import router
from backend.app.core.config import web_settings
from backend.app.db.models import Job
from backend.app.db.session import Base, SessionLocal, engine

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("n01.api")

Base.metadata.create_all(bind=engine)
with SessionLocal() as _db:
    _db.query(Job).filter(Job.status.in_(["queued", "running"])).update(
        {"status": "failed", "message": "Interrupted by server restart"},
        synchronize_session=False,
    )
    _db.commit()

app = FastAPI(title="N01 AI Engineering Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=web_settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_rate_lock = threading.Lock()
_rate_buckets: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(client_ip: str) -> bool:
    limit = web_settings.rate_limit_per_minute
    if web_settings.redis_url:
        try:
            import redis

            r = redis.from_url(web_settings.redis_url)
            key = f"n01:rl:{client_ip}:{int(time.time() // 60)}"
            cnt = r.incr(key)
            if cnt == 1:
                r.expire(key, 60)
            return cnt <= limit
        except Exception:
            pass

    now = time.time()
    cutoff = now - 60.0
    with _rate_lock:
        recent = [t for t in _rate_buckets[client_ip] if t > cutoff]
        if len(recent) >= limit:
            _rate_buckets[client_ip] = recent
            return False
        recent.append(now)
        _rate_buckets[client_ip] = recent
        return True


@app.middleware("http")
async def security_observability_middleware(request: Request, call_next) -> Response:
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    client_ip = request.client.host if request.client else "unknown"
    if request.method in {"POST", "PUT", "DELETE", "PATCH"} and not _check_rate_limit(client_ip):
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"}, headers={"X-Request-ID": req_id})

    start = time.time()
    response = await call_next(request)
    duration_ms = round((time.time() - start) * 1000, 2)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    logger.info(
        json.dumps(
            {
                "event": "http_request",
                "request_id": req_id,
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": duration_ms,
            }
        )
    )
    return response


app.include_router(router)
