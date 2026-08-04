from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class PositionResponse(BaseModel):
    time: datetime
    mmsi: str
    lat: float
    lon: float
    speed: Optional[float] = None
    heading: Optional[float] = None
    course: Optional[float] = None
    status: Optional[int] = None
