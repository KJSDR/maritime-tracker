from __future__ import annotations

import asyncio
import json
import logging

import asyncpg

from src.config import settings
from src.ingestion.parser import PositionRecord, VesselInfo
from src.utils.mid import mmsi_to_flag

logger = logging.getLogger(__name__)

_REDIS_TTL = 3600  # 1 hour


class BatchWriter:
    def __init__(self, pool: asyncpg.Pool, redis):
        self._pool = pool
        self._redis = redis
        self._positions: list[PositionRecord] = []
        self._vessels: list[VesselInfo] = []
        self._lock = asyncio.Lock()
        self._interval = settings.batch_write_interval_ms / 1000.0

    async def enqueue(self, record: PositionRecord | VesselInfo) -> None:
        async with self._lock:
            if isinstance(record, PositionRecord):
                self._positions.append(record)
            else:
                self._vessels.append(record)

    async def run(self) -> None:
        logger.info("BatchWriter started (interval=%.3fs)", self._interval)
        while True:
            await asyncio.sleep(self._interval)
            await self._flush()

    async def _flush(self) -> None:
        async with self._lock:
            positions = self._positions[:]
            vessels = self._vessels[:]
            self._positions.clear()
            self._vessels.clear()

        if not positions and not vessels:
            return

        async with self._pool.acquire() as conn:
            if vessels:
                await self._write_vessels(conn, vessels)
            if positions:
                await self._ensure_vessel_stubs(conn, positions)
                await self._write_positions(conn, positions)

    async def _ensure_vessel_stubs(self, conn: asyncpg.Connection, records: list[PositionRecord]) -> None:
        mmsis = list({r.mmsi for r in records})
        rows = [(m, mmsi_to_flag(m)) for m in mmsis]
        try:
            await conn.executemany(
                """
                INSERT INTO vessels (mmsi, flag) VALUES ($1, $2)
                ON CONFLICT (mmsi) DO UPDATE SET
                    flag = COALESCE(vessels.flag, EXCLUDED.flag)
                """,
                rows,
            )
        except Exception:
            logger.exception("Failed to upsert vessel stubs")

    async def _write_positions(self, conn: asyncpg.Connection, records: list[PositionRecord]) -> None:
        rows = [
            (
                r.time, r.mmsi, r.lat, r.lon,
                r.speed, r.heading, r.course, r.status,
                f"SRID=4326;POINT({r.lon} {r.lat})",
            )
            for r in records
        ]
        try:
            await conn.executemany(
                """
                INSERT INTO positions (time, mmsi, lat, lon, speed, heading, course, status, location)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, ST_GeogFromText($9))
                """,
                rows,
            )
            logger.debug("Wrote %d position records", len(rows))
        except Exception:
            logger.exception("Failed to write positions batch (%d rows)", len(rows))
            return

        # Keep latest per MMSI for vessel last_position upsert and Redis cache
        latest: dict[str, PositionRecord] = {}
        for r in records:
            if r.mmsi not in latest or r.time > latest[r.mmsi].time:
                latest[r.mmsi] = r

        vessel_rows = [
            (mmsi, f"SRID=4326;POINT({r.lon} {r.lat})", r.time)
            for mmsi, r in latest.items()
        ]
        try:
            await conn.executemany(
                """
                INSERT INTO vessels (mmsi, last_position, last_seen)
                VALUES ($1, ST_GeogFromText($2), $3)
                ON CONFLICT (mmsi) DO UPDATE SET
                    last_position = EXCLUDED.last_position,
                    last_seen     = EXCLUDED.last_seen
                """,
                vessel_rows,
            )
        except Exception:
            logger.exception("Failed to update vessel last_position")

        pipe = self._redis.pipeline()
        for mmsi, r in latest.items():
            key = f"vessel:{mmsi}:latest"
            data = {
                "mmsi": r.mmsi,
                "lat": r.lat,
                "lon": r.lon,
                "speed": r.speed,
                "heading": r.heading,
                "course": r.course,
                "status": r.status,
                "time": r.time.isoformat(),
            }
            pipe.set(key, json.dumps(data), ex=_REDIS_TTL)
        try:
            await pipe.execute()
        except Exception:
            logger.exception("Failed to update Redis latest position cache")

    async def _write_vessels(self, conn: asyncpg.Connection, records: list[VesselInfo]) -> None:
        deduped: dict[str, VesselInfo] = {}
        for r in records:
            deduped[r.mmsi] = r

        rows = [
            (v.mmsi, v.name, v.vessel_type, v.flag, v.length, v.width, v.imo, v.callsign)
            for v in deduped.values()
        ]
        try:
            await conn.executemany(
                """
                INSERT INTO vessels (mmsi, name, vessel_type, flag, length, width, imo, callsign)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (mmsi) DO UPDATE SET
                    name        = COALESCE(EXCLUDED.name, vessels.name),
                    vessel_type = COALESCE(EXCLUDED.vessel_type, vessels.vessel_type),
                    flag        = COALESCE(EXCLUDED.flag, vessels.flag),
                    length      = COALESCE(EXCLUDED.length, vessels.length),
                    width       = COALESCE(EXCLUDED.width, vessels.width),
                    imo         = COALESCE(EXCLUDED.imo, vessels.imo),
                    callsign    = COALESCE(EXCLUDED.callsign, vessels.callsign),
                    last_seen   = NOW()
                """,
                rows,
            )
            logger.debug("Upserted %d vessel records", len(rows))
        except Exception:
            logger.exception("Failed to write vessels batch (%d rows)", len(rows))
