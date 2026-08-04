from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class VesselSummary(BaseModel):
    mmsi: str
    name: Optional[str] = None
    vessel_type: Optional[int] = None
    flag: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    speed: Optional[float] = None
    heading: Optional[float] = None
    time: Optional[datetime] = None


class VesselDetail(BaseModel):
    mmsi: str
    name: Optional[str] = None
    vessel_type: Optional[int] = None
    flag: Optional[str] = None
    length: Optional[float] = None
    width: Optional[float] = None
    imo: Optional[str] = None
    callsign: Optional[str] = None
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
