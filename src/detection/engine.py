import asyncio
import json
import logging

from src.config import settings
from src.database import get_pg_pool
from src.detection import dark_vessel, port_events, speed

logger = logging.getLogger(__name__)


async def _write_anomalies(conn, anomalies: list[dict]) -> None:
    for a in anomalies:
        existing = await conn.fetchval(
            """
            SELECT id FROM anomalies
            WHERE mmsi = $1 AND anomaly_type = $2
              AND detected_at >= NOW() - INTERVAL '1 hour'
            """,
            a["mmsi"], a["anomaly_type"],
        )
        if existing:
            continue
        await conn.execute(
            """
            INSERT INTO anomalies (mmsi, anomaly_type, severity, description, metadata)
            VALUES ($1, $2, $3, $4, $5)
            """,
            a["mmsi"], a["anomaly_type"], a["severity"],
            a.get("description"), a.get("metadata"),
        )


async def _run_detectors(pool) -> None:
    async with pool.acquire() as conn:
        detectors = [
            ("speed",       lambda: speed.query(conn),       lambda r: speed.detect(r, settings.speed_anomaly_threshold_knots)),
            ("dark_vessel", lambda: dark_vessel.query(conn), lambda r: dark_vessel.detect(r, settings.dark_vessel_threshold_minutes)),
            ("port_events", lambda: port_events.query(conn), lambda r: port_events.detect(r)),
        ]
        for name, query_fn, detect_fn in detectors:
            try:
                rows = await query_fn()
                anomalies = detect_fn(rows)
                if anomalies:
                    await _write_anomalies(conn, anomalies)
                    logger.info("%s: %d anomalies written", name, len(anomalies))
            except Exception:
                logger.exception("%s detector failed", name)


async def run(pool=None) -> None:
    if pool is None:
        pool = await get_pg_pool()
    logger.info("Detection engine started (interval=%ds)", settings.detection_interval_seconds)
    while True:
        await asyncio.sleep(settings.detection_interval_seconds)
        try:
            await _run_detectors(pool)
        except Exception:
            logger.exception("Detection cycle failed")
