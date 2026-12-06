from typing import Literal

from pydantic import BaseModel, ConfigDict

from backend.schemas.common import UTCDatetime

AnalysisKind = Literal["face", "voice", "multimodal"]


class AnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: AnalysisKind
    prediction: str
    confidence: float
    scores: dict[str, float]
    details: dict | None = None
    created_at: UTCDatetime


class AnalysisPage(BaseModel):
    items: list[AnalysisOut]
    total: int
    page: int
    page_size: int
    pages: int


class EmotionCount(BaseModel):
    emotion: str
    count: int


class AnalysisStats(BaseModel):
    total: int
    this_month: int
    by_kind: dict[str, int]
    top_emotion: str | None
    distribution: list[EmotionCount]
    recent: list[AnalysisOut]
