import asyncio
import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.database import get_redis

router = APIRouter()
logger = logging.getLogger(__name__)

_POLL_INTERVAL = 2  # seconds


@router.websocket("")
async def stream(ws: WebSocket, mmsi: Optional[str] = None):
    await ws.accept()
    redis = await get_redis()
    logger.info("WebSocket connected (mmsi=%s)", mmsi)
    try:
        while True:
            if mmsi:
                raw = await redis.get(f"vessel:{mmsi}:latest")
                if raw:
                    await ws.send_text(raw)
            else:
                keys: list[str] = []
                async for key in redis.scan_iter("vessel:*:latest", count=200):
                    keys.append(key)
                if keys:
                    values = await redis.mget(*keys)
                    updates = [json.loads(v) for v in values if v is not None]
                    if updates:
                        await ws.send_json(updates)
            await asyncio.sleep(_POLL_INTERVAL)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected (mmsi=%s)", mmsi)
    except Exception:
        logger.exception("WebSocket error (mmsi=%s)", mmsi)
