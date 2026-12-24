from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TraceExample(BaseModel):
    example_type: Literal["retrieval", "critique", "reconstruction", "action"]
    split: Literal["train", "validation", "test"]
    input_text: str = Field(min_length=1, max_length=12000)
    target_text: str = Field(min_length=1, max_length=12000)
    source_run_id: str
    success: bool
