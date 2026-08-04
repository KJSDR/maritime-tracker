from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Union

from src.utils.mid import mmsi_to_flag


class AISValidationError(ValueError):
    pass


@dataclass
class PositionRecord:
    mmsi: str
    time: datetime
    lat: float
    lon: float
    speed: Optional[float]
    heading: Optional[int]
    course: Optional[float]
    status: Optional[int]


@dataclass
class VesselInfo:
    mmsi: str
    name: Optional[str]
    vessel_type: Optional[int]
    flag: Optional[str]
    length: Optional[float]
    width: Optional[float]
    imo: Optional[str]
    callsign: Optional[str]


def _validate_mmsi(mmsi: str) -> str:
    if not mmsi.isdigit() or len(mmsi) != 9:
        raise AISValidationError(f"MMSI must be exactly 9 digits, got: {repr(mmsi)}")
    return mmsi


def _validate_lat(lat: float) -> float:
    if not (-90 <= lat <= 90):
        raise AISValidationError(f"lat out of range [-90, 90]: {lat}")
    return lat


def _validate_lon(lon: float) -> float:
    if not (-180 <= lon <= 180):
        raise AISValidationError(f"lon out of range [-180, 180]: {lon}")
    return lon


def _parse_position_report(raw: dict, mmsi: str, time: datetime) -> PositionRecord:
    pr = raw["Message"]["PositionReport"]

    lat = _validate_lat(pr["Latitude"])
    lon = _validate_lon(pr["Longitude"])

    raw_speed = pr.get("Sog")
    speed = None if raw_speed is None or raw_speed >= 102.3 else raw_speed

    raw_heading = pr.get("TrueHeading")
    heading = None if raw_heading is None or raw_heading >= 511 else raw_heading

    raw_course = pr.get("Cog")
    course = None if raw_course is None or raw_course >= 360.0 else raw_course

    status = pr.get("NavigationalStatus")
    if status == 15:
        status = None

    return PositionRecord(
        mmsi=mmsi,
        time=time,
        lat=lat,
        lon=lon,
        speed=speed,
        heading=heading,
        course=course,
        status=status,
    )


def _parse_ship_static(raw: dict, mmsi: str) -> VesselInfo:
    sd = raw["Message"]["ShipStaticData"]

    dim = sd.get("Dimension", {})
    a = dim.get("A", 0) or 0
    b = dim.get("B", 0) or 0
    c = dim.get("C", 0) or 0
    d = dim.get("D", 0) or 0
    length = (a + b) or None
    width = (c + d) or None

    imo_raw = sd.get("ImoNumber")
    imo = str(imo_raw) if imo_raw else None

    return VesselInfo(
        mmsi=mmsi,
        name=sd.get("Name"),
        vessel_type=sd.get("Type"),
        flag=sd.get("CountryCode") or mmsi_to_flag(mmsi),
        length=float(length) if length else None,
        width=float(width) if width else None,
        imo=imo,
        callsign=sd.get("CallSign"),
    )


def parse_message(raw: dict) -> Optional[Union[PositionRecord, VesselInfo]]:
    msg_type = raw.get("MessageType")
    meta = raw.get("MetaData", {})

    if msg_type not in ("PositionReport", "ShipStaticData"):
        return None

    raw_mmsi = str(meta.get("MMSI", ""))
    # zero-pad only if exactly 8 digits (leading zero stripped by some feeds)
    if raw_mmsi.isdigit() and len(raw_mmsi) == 8:
        raw_mmsi = raw_mmsi.zfill(9)

    mmsi = _validate_mmsi(raw_mmsi)

    time_str = meta.get("time_utc", "")
    try:
        time = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        time = datetime.utcnow()

    if msg_type == "PositionReport":
        return _parse_position_report(raw, mmsi, time)
    else:
        return _parse_ship_static(raw, mmsi)
