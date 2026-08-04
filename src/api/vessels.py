import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from src.database import get_pg_pool, get_redis
from src.models.anomaly import AnomalyResponse
from src.models.position import PositionResponse
from src.models.vessel import VesselDetail, VesselSummary

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("", response_model=list[VesselSummary])
async def list_vessels(
    limit: int = Query(100, ge=1, le=1000),
    vessel_type: Optional[int] = None,
    pool=Depends(get_pg_pool),
    redis=Depends(get_redis),
):
    if vessel_type is not None:
        # vessel_type is not stored in the Redis cache, so fall back to PostgreSQL
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT mmsi, name, vessel_type, flag, last_seen AS time,
                       ST_Y(last_position::geometry) AS lat,
                       ST_X(last_position::geometry) AS lon
                FROM vessels
                WHERE vessel_type = $1 AND last_position IS NOT NULL
                LIMIT $2
                """,
                vessel_type, limit,
            )
        return [VesselSummary(**dict(r)) for r in rows]

    # Default path: read latest positions from Redis cache
    keys: list[str] = []
    async for key in redis.scan_iter("vessel:*:latest", count=200):
        keys.append(key)
        if len(keys) >= limit:
            break
    if not keys:
        return []

    values = await redis.mget(*keys)
    results = []
    for raw in values:
        if raw is None:
            continue
        data = json.loads(raw)
        results.append(VesselSummary(
            mmsi=data["mmsi"],
            lat=data["lat"],
            lon=data["lon"],
            speed=data.get("speed"),
            heading=data.get("heading"),
            time=datetime.fromisoformat(data["time"]),
        ))
    return results


# /area must be defined before /{mmsi} so FastAPI doesn't match "area" as an MMSI
@router.get("/area", response_model=list[VesselSummary])
async def vessels_in_area(
    min_lat: float = Query(...),
    max_lat: float = Query(...),
    min_lon: float = Query(...),
    max_lon: float = Query(...),
    pool=Depends(get_pg_pool),
):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT v.mmsi, v.name, v.vessel_type, v.flag, v.last_seen AS time,
                   ST_Y(v.last_position::geometry) AS lat,
                   ST_X(v.last_position::geometry) AS lon,
                   p.speed, p.heading
            FROM vessels v
            LEFT JOIN LATERAL (
                SELECT speed, heading
                FROM positions
                WHERE mmsi = v.mmsi
                ORDER BY time DESC
                LIMIT 1
            ) p ON true
            WHERE v.last_position IS NOT NULL
              AND ST_Within(
                v.last_position::geometry,
                ST_MakeEnvelope($1, $2, $3, $4, 4326)
              )
            """,
            min_lon, min_lat, max_lon, max_lat,
        )
    return [VesselSummary(**dict(r)) for r in rows]


@router.get("/{mmsi}", response_model=VesselDetail)
async def get_vessel(mmsi: str, pool=Depends(get_pg_pool)):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT mmsi, name, vessel_type, flag, length, width, imo, callsign,
                   first_seen, last_seen,
                   ST_Y(last_position::geometry) AS lat,
                   ST_X(last_position::geometry) AS lon
            FROM vessels
            WHERE mmsi = $1
            """,
            mmsi,
        )
    if row is None:
        raise HTTPException(status_code=404, detail="Vessel not found")
    return VesselDetail(**dict(row))


@router.get("/{mmsi}/history", response_model=list[PositionResponse])
async def vessel_history(
    mmsi: str,
    start: datetime = Query(...),
    end: datetime = Query(...),
    limit: int = Query(1000, ge=1, le=10000),
    pool=Depends(get_pg_pool),
):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT time, mmsi, lat, lon, speed, heading, course, status
            FROM positions
            WHERE mmsi = $1 AND time >= $2 AND time <= $3
            ORDER BY time DESC
            LIMIT $4
            """,
            mmsi, start, end, limit,
        )
    return [PositionResponse(**dict(r)) for r in rows]


@router.get("/{mmsi}/anomalies", response_model=list[AnomalyResponse])
async def vessel_anomalies(
    mmsi: str,
    limit: int = Query(50, ge=1, le=500),
    pool=Depends(get_pg_pool),
):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, mmsi, anomaly_type, severity, description, detected_at, metadata
            FROM anomalies
            WHERE mmsi = $1
            ORDER BY detected_at DESC
            LIMIT $2
            """,
            mmsi, limit,
        )
    return [AnomalyResponse(**dict(r)) for r in rows]
