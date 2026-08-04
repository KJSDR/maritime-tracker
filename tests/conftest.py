import json
import os
import pytest
from contextlib import asynccontextmanager

# Must be set before any src imports so pydantic-settings can initialise Settings
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost/test")
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch


def _make_mock_conn():
    conn = AsyncMock()
    conn.fetch.return_value = []
    conn.fetchrow.return_value = None
    conn.fetchval.return_value = None
    return conn


def _make_mock_pool(conn):
    @asynccontextmanager
    async def _acquire():
        yield conn

    pool = MagicMock()
    pool.acquire = _acquire
    return pool


async def _async_gen(items):
    for item in items:
        yield item


@pytest.fixture
def mock_conn():
    return _make_mock_conn()


@pytest.fixture
def api_client(mock_conn):
    from src.main import app
    from src.database import get_pg_pool, get_redis

    pool = _make_mock_pool(mock_conn)
    redis = AsyncMock()
    redis.ping.return_value = True
    redis.scan_iter = MagicMock(side_effect=lambda *a, **kw: _async_gen([]))
    redis.mget.return_value = []

    async def _pool():
        return pool

    async def _redis():
        return redis

    app.dependency_overrides[get_pg_pool] = _pool
    app.dependency_overrides[get_redis] = _redis

    with patch("src.main.get_pg_pool", new_callable=AsyncMock, return_value=pool), \
         patch("src.main.get_redis", new_callable=AsyncMock, return_value=redis), \
         patch("src.main.close_connections", new_callable=AsyncMock), \
         patch("src.detection.engine.run", new_callable=AsyncMock):
        from fastapi.testclient import TestClient
        with TestClient(app) as client:
            yield client, mock_conn, redis

    app.dependency_overrides.clear()


# Shared fixture data
VESSEL_ROW = {
    "mmsi": "123456789",
    "name": "EVER GIVEN",
    "vessel_type": 70,
    "flag": "PAN",
    "lat": 51.9,
    "lon": 4.1,
    "time": datetime(2026, 6, 17, 12, 0, 0, tzinfo=timezone.utc),
    "speed": None,
    "heading": None,
}

VESSEL_DETAIL_ROW = {
    **VESSEL_ROW,
    "length": 400.0,
    "width": 59.0,
    "imo": "9811000",
    "callsign": "A8IG4",
    "first_seen": datetime(2026, 6, 1, 0, 0, 0, tzinfo=timezone.utc),
    "last_seen": datetime(2026, 6, 17, 12, 0, 0, tzinfo=timezone.utc),
}

POSITION_ROW = {
    "time": datetime(2026, 6, 17, 12, 0, 0, tzinfo=timezone.utc),
    "mmsi": "123456789",
    "lat": 51.9,
    "lon": 4.1,
    "speed": 12.5,
    "heading": 180.0,
    "course": 182.0,
    "status": 0,
}

REDIS_VESSEL = json.dumps({
    "mmsi": "123456789",
    "lat": 51.9,
    "lon": 4.1,
    "speed": 12.5,
    "heading": 180,
    "course": 182.0,
    "status": 0,
    "time": "2026-06-17T12:00:00+00:00",
})
