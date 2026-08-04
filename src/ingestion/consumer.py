from __future__ import annotations

import asyncio
import json
import logging
import signal

import websockets

from src.config import settings
from src.database import close_connections, get_pg_pool, get_redis
from src.ingestion.parser import AISValidationError, parse_message
from src.ingestion.writer import BatchWriter

logger = logging.getLogger(__name__)

AIS_STREAM_URL = "wss://stream.aisstream.io/v0/stream"


async def _connect_loop(writer: BatchWriter) -> None:
    retry_delay = 5
    while True:
        try:
            logger.info("Connecting to aisstream.io...")
            async with websockets.connect(AIS_STREAM_URL, ping_interval=30) as ws:
                subscribe_msg = {
                    "APIKey": settings.ais_stream_api_key,
                    "BoundingBoxes": [[[-90, -180], [90, 180]]],
                }
                await ws.send(json.dumps(subscribe_msg))
                logger.info("Subscribed to global AIS stream")
                retry_delay = 5

                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                        record = parse_message(msg)
                        if record is not None:
                            await writer.enqueue(record)
                    except AISValidationError as e:
                        logger.debug("AIS validation error: %s", e)
                    except Exception:
                        logger.exception("Error processing AIS message")

        except websockets.ConnectionClosed as e:
            logger.warning("WebSocket closed: %s. Reconnecting in %ds...", e, retry_delay)
        except Exception:
            logger.exception("Consumer error. Reconnecting in %ds...", retry_delay)

        await asyncio.sleep(retry_delay)
        retry_delay = min(retry_delay * 2, 60)


async def run() -> None:
    pool = await get_pg_pool()
    redis = await get_redis()
    writer = BatchWriter(pool, redis)

    flush_task = asyncio.create_task(writer.run())
    connect_task = asyncio.create_task(_connect_loop(writer))

    try:
        await asyncio.gather(flush_task, connect_task)
    except asyncio.CancelledError:
        flush_task.cancel()
        connect_task.cancel()
        await asyncio.gather(flush_task, connect_task, return_exceptions=True)


if __name__ == "__main__":
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    loop = asyncio.new_event_loop()
    main_task: asyncio.Task | None = None

    def _shutdown(sig: signal.Signals) -> None:
        logger.info("Shutting down consumer (signal %s)", sig.name)
        if main_task and not main_task.done():
            main_task.cancel()

    for s in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(s, _shutdown, s)

    try:
        main_task = loop.create_task(run())
        loop.run_until_complete(main_task)
    finally:
        loop.run_until_complete(close_connections())
        loop.close()
        logger.info("Consumer stopped")
