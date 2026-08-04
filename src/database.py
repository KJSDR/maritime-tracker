from __future__ import annotations

import json

import asyncpg
import redis.asyncio as aioredis
from src.config import settings

_pg_pool: asyncpg.Pool | None = None
_redis: aioredis.Redis | None = None


async def _init_conn(conn: asyncpg.Connection) -> None:
    await conn.set_type_codec(
        "jsonb",
        encoder=json.dumps,
        decoder=json.loads,
        schema="pg_catalog",
    )


async def get_pg_pool() -> asyncpg.Pool:
    global _pg_pool
    if _pg_pool is None:
        _pg_pool = await asyncpg.create_pool(
            settings.database_url, min_size=2, max_size=10, init=_init_conn
        )
    return _pg_pool


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def close_connections():
    global _pg_pool, _redis
    if _pg_pool:
        await _pg_pool.close()
        _pg_pool = None
    if _redis:
        await _redis.aclose()
        _redis = None
