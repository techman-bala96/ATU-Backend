from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SlotBBox(BaseModel):
    x: int
    y: int
    w: int
    h: int


class SlotBBoxNormalized(BaseModel):
    x: float
    y: float
    w: float
    h: float


class BlueprintSlot(BaseModel):
    slot_name: str
    bbox: SlotBBox
    bbox_norm: SlotBBoxNormalized | None = None
    instruction_text: str | None = None
    mask_type: str
    vector_path: list[Any] | None = None
    mask_path: str | None = None
    transform_matrix: list[float] | None = None
    z_index: int = 0
    blend_mode: str | None = None
    overlaps_with: list[str] = Field(default_factory=list)


class BlueprintCanvas(BaseModel):
    width: int
    height: int


class BlueprintData(BaseModel):
    template_id: str
    event_type: str
    orientation: str
    sheet_size: str
    style_type: str
    canvas: BlueprintCanvas
    slots: list[BlueprintSlot]


class TemplateOut(BaseModel):
    id: str
    event_type: str
    orientation: str
    sheet_size: str
    style_type: str
    folder_path: str
    preview_url: str
    blueprint_path: str
    canvas_width: int
    canvas_height: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TemplateDetail(TemplateOut):
    slots: list[BlueprintSlot] = Field(default_factory=list)
