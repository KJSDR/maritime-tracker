from fastapi import APIRouter

from src.api.anomalies import router as anomalies_router
from src.api.ports import router as ports_router
from src.api.stream import router as stream_router
from src.api.vessels import router as vessels_router

router = APIRouter()
router.include_router(vessels_router, prefix="/vessels", tags=["vessels"])
router.include_router(anomalies_router, prefix="/anomalies", tags=["anomalies"])
router.include_router(ports_router, prefix="/ports", tags=["ports"])
router.include_router(stream_router, prefix="/stream", tags=["stream"])
