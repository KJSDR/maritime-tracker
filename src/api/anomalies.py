from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from src.database import get_pg_pool
from src.models.anomaly import AnomalyResponse

router = APIRouter()


@router.get("", response_model=list[AnomalyResponse])
async def list_anomalies(
    type: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = Query(50, ge=1, le=500),
    pool=Depends(get_pg_pool),
):
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, mmsi, anomaly_type, severity, description, detected_at, metadata
            FROM anomalies
            WHERE ($1::text IS NULL OR anomaly_type = $1)
              AND ($2::text IS NULL OR severity = $2)
            ORDER BY detected_at DESC
            LIMIT $3
            """,
            type, severity, limit,
        )
    return [AnomalyResponse(**dict(r)) for r in rows]


@router.get("/{anomaly_id}", response_model=AnomalyResponse)
async def get_anomaly(anomaly_id: int, pool=Depends(get_pg_pool)):
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT id, mmsi, anomaly_type, severity, description, detected_at, metadata
            FROM anomalies WHERE id = $1
            """,
            anomaly_id,
        )
    if row is None:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    return AnomalyResponse(**dict(row))
