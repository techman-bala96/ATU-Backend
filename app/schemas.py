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


class SlotBrief(BaseModel):
    """Structured per-slot briefing extracted from PSD layer names / instruction layers.

    Consumed by AGI for matching (roles, counts, scene) while `instruction_text`
    remains the human-readable briefing string.
    """

    scene_type: str | None = None
    chapter: str | None = None
    must_include_roles: list[str] = Field(default_factory=list)
    must_exclude_roles: list[str] = Field(default_factory=list)
    min_faces: int | None = None
    max_faces: int | None = None
    pose_type: str | None = None
    required_objects: list[str] = Field(default_factory=list)
    free_text: str | None = None
    raw_layer_name: str | None = None
    source: str | None = None
    sheet_index: int | None = None
    sheet_kind: str | None = None


class BlueprintSlot(BaseModel):
    slot_name: str
    bbox: SlotBBox
    bbox_norm: SlotBBoxNormalized | None = None
    instruction_text: str | None = None
    slot_brief: SlotBrief | None = None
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


class BlueprintSheet(BaseModel):
    """One physical/design sheet inside a multi-sheet Indian album template."""

    sheet_index: int
    sheet_kind: str  # cover | flyleaf | transparent | chapter | spread | specialty | closing
    title: str
    specialty: str | None = None  # flyleaf | transparent | acetate | die_cut | gatefold | None
    chapter: str | None = None
    slots: list[BlueprintSlot] = Field(default_factory=list)


class BlueprintData(BaseModel):
    template_id: str
    event_type: str
    orientation: str
    sheet_size: str
    style_type: str
    canvas: BlueprintCanvas
    slots: list[BlueprintSlot]
    sheets: list[BlueprintSheet] = Field(default_factory=list)
    instruction_convention_version: str = "atu-slot-brief-v1"
    library_key: str | None = None
    sheet_count: int | None = None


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
    sheets: list[BlueprintSheet] = Field(default_factory=list)
    sheet_count: int | None = None
    library_key: str | None = None
