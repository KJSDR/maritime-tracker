from typing import Optional
from pydantic import BaseModel


class PortResponse(BaseModel):
    id: int
    name: str
    country: Optional[str] = None
    locode: Optional[str] = None
