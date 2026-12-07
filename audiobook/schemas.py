from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2_000_000)
    target_words: int = Field(default=90, ge=40, le=150)


class BookRequest(TextRequest):
    speaker: str
    language: str
    seed: int = Field(default=42, ge=1, le=2_147_483_647)
    pause_ms: int = Field(default=200, ge=0, le=1000)
    output_format: Literal["wav", "mp3"] = "wav"
    original_filename: str = Field(default="Pasted text", max_length=200)
    upload_size: int = Field(default=0, ge=0, le=50 * 1024 * 1024)
    upload_id: str | None = None


class AssemblyRequest(BaseModel):
    pause_ms: int = Field(default=200, ge=0, le=1000)
    output_format: Literal["wav", "mp3"] = "wav"


class PreviewRequest(BaseModel):
    speaker: str
    language: str
    seed: int = Field(default=42, ge=1, le=2_147_483_647)


class SegmentResponse(BaseModel):
    segments: list[str]
    word_count: int
    estimated_audio_seconds: float
    maximum_words: int


class ProgressResponse(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str
    status: str
    total_segments: int
    completed_segments: int
    percentage: float
    elapsed_seconds: float
    estimated_remaining_seconds: float | None


class PreviewResponse(BaseModel):
    status: str
    error: str | None = None
    token: str | None = None
