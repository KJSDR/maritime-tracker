import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.config import settings
from src.database import close_connections, get_pg_pool, get_redis
from src.detection import engine as detection_engine

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

_start_time = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = await get_pg_pool()
    await get_redis()
    detection_task = asyncio.create_task(detection_engine.run(pool))
    logger.info("HarborWatch API started")
    yield
    detection_task.cancel()
    await asyncio.gather(detection_task, return_exceptions=True)
    await close_connections()
    logger.info("HarborWatch API shutdown")


app = FastAPI(title="HarborWatch", version="0.1.0", lifespan=lifespan)

from src.api.router import router  # noqa: E402 — imported after app to avoid circular init

app.include_router(router)


@app.get("/health", tags=["system"])
async def health():
    pool = await get_pg_pool()
    redis = await get_redis()

    db_ok = False
    redis_ok = False

    try:
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        db_ok = True
    except Exception:
        logger.warning("DB health check failed", exc_info=True)

    try:
        await redis.ping()
        redis_ok = True
    except Exception:
        logger.warning("Redis health check failed", exc_info=True)

    status = "ok" if db_ok and redis_ok else "degraded"
    return {
        "status": status,
        "db": db_ok,
        "redis": redis_ok,
        "uptime_seconds": round(time.time() - _start_time, 1),
    }


@app.get("/stats", tags=["system"])
async def stats():
    redis = await get_redis()
    pool = await get_pg_pool()

    vessel_count = 0
    try:
        async with pool.acquire() as conn:
            vessel_count = await conn.fetchval("SELECT COUNT(*) FROM vessels") or 0
    except Exception:
        logger.warning("Stats DB query failed", exc_info=True)

    cached_vessels = 0
    try:
        cursor = redis.scan_iter("vessel:*:latest")
        async for _ in cursor:
            cached_vessels += 1
    except Exception:
        logger.warning("Stats Redis query failed", exc_info=True)

    return {
        "vessel_count": vessel_count,
        "cached_vessels": cached_vessels,
        "uptime_seconds": round(time.time() - _start_time, 1),
    }
