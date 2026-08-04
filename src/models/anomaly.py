from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel


class AnomalyResponse(BaseModel):
    id: int
    mmsi: str
    anomaly_type: str
    severity: str
    description: Optional[str] = None
    detected_at: datetime
    metadata: Optional[Any] = None
