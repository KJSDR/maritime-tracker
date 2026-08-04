from fastapi import APIRouter, Depends, HTTPException

from src.database import get_pg_pool
from src.models.port import PortResponse
from src.models.vessel import VesselSummary

router = APIRouter()


@router.get("", response_model=list[PortResponse])
async def list_ports(pool=Depends(get_pg_pool)):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, name, country, locode FROM ports ORDER BY name"
        )
    return [PortResponse(**dict(r)) for r in rows]


@router.get("/{port_id}/vessels", response_model=list[VesselSummary])
async def vessels_in_port(port_id: int, pool=Depends(get_pg_pool)):
    async with pool.acquire() as conn:
        port = await conn.fetchval("SELECT id FROM ports WHERE id = $1", port_id)
        if port is None:
            raise HTTPException(status_code=404, detail="Port not found")
        rows = await conn.fetch(
            """
            SELECT v.mmsi, v.name, v.vessel_type, v.flag, v.last_seen AS time,
                   ST_Y(v.last_position::geometry) AS lat,
                   ST_X(v.last_position::geometry) AS lon
            FROM vessels v
            JOIN ports p ON p.id = $1
            WHERE v.last_position IS NOT NULL
              AND ST_Covers(p.boundary, v.last_position)
            """,
            port_id,
        )
    return [VesselSummary(**dict(r)) for r in rows]
