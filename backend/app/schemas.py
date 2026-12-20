from pydantic import BaseModel
from typing import Optional, Any

class VideoRecord(BaseModel):
    id: str
    filename: str
    status: str
    duration_seconds: Optional[float] = None
    message: str

class AnalysisStatus(BaseModel):
    video_id: str
    status: str
    progress: int
    message: str
    results: Optional[dict[str, Any]] = None
