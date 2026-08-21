"""Failure injection.

Turned on by default. Disable with CHAOS_ENABLED=false if you need a clean
run while debugging the stub itself.
"""

import os
import random
import time

from fastapi import Request
from fastapi.responses import JSONResponse

CHAOS_ENABLED = os.getenv("CHAOS_ENABLED", "true").lower() != "false"

# Roughly 1 request in 8 gets rate limited, anywhere.
RATE_LIMIT_PROBABILITY = float(os.getenv("RATE_LIMIT_PROBABILITY", "0.125"))

# Kantata time entries is the flaky one. Real world: it is the heaviest query.
FLAKY_PATHS = {
    "/kantata/time_entries": float(os.getenv("TIME_ENTRIES_ERROR_RATE", "0.30")),
}

# Added latency, in seconds, to make sequential-vs-concurrent choices matter.
LATENCY_RANGE = (0.05, 0.35)


async def chaos_middleware(request: Request, call_next):
    path = request.url.path.rstrip("/")

    if not CHAOS_ENABLED or path in ("/", "/health", "/docs", "/openapi.json", "/redoc"):
        return await call_next(request)

    time.sleep(random.uniform(*LATENCY_RANGE))

    if random.random() < RATE_LIMIT_PROBABILITY:
        return JSONResponse(
            status_code=429,
            content={
                "error": "rate_limit_exceeded",
                "message": "Too many requests. Back off and retry.",
            },
            headers={"Retry-After": str(random.choice([1, 1, 2, 3]))},
        )

    error_rate = FLAKY_PATHS.get(path)
    if error_rate and random.random() < error_rate:
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "message": "Upstream query failed.",
            },
        )

    return await call_next(request)
