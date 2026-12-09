from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SafetyStatus(str, Enum):
    HAZARD = "HAZARD"
    SAFE_REPAIR = "SAFE_REPAIR"
    NEEDS_MORE_INFO = "NEEDS_MORE_INFO"


class TicketStatus(str, Enum):
    DIAGNOSED = "DIAGNOSED"
    PARTS_ORDERED = "PARTS_ORDERED"
    PARTS_READY = "PARTS_READY"
    REPAIRING = "REPAIRING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ManualReference(BaseModel):
    title: str
    url: str
    snippet: str = ""
    steps: list[str] = Field(default_factory=list)


class PartListing(BaseModel):
    title: str
    vendor: str
    url: str
    price_sgd: float | None = None
    price_text: str = ""
    snippet: str = ""


class CostComparison(BaseModel):
    part_cost_sgd: float | None = None
    replacement_device_sgd: float
    savings_sgd: float | None = None
    summary: str


class IntakeResponse(BaseModel):
    intake_id: str
    transcript: str
    device_name: str
    device_model: str
    fault_summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    needs_more_info: bool = False
    retake_prompt: str | None = None
    safety_status: SafetyStatus
    safety_flags: list[str] = Field(default_factory=list)
    recommended_part_name: str = ""
    recommended_part_number: str = ""
    manual: ManualReference | None = None
    part_listings: list[PartListing] = Field(default_factory=list)
    cost_comparison: CostComparison
    photo_urls: list[str] = Field(default_factory=list)
    model_used: str


class RepairSummary(BaseModel):
    summary: str
    before_photo_url: str | None = None
    after_photo_url: str | None = None
    actions_count: int = 0
    run_id: str | None = None
    completed_at: datetime


class Ticket(BaseModel):
    ticket_id: str
    intake_id: str
    device_name: str
    device_model: str
    fault_summary: str
    safety_status: SafetyStatus
    safety_flags: list[str] = Field(default_factory=list)
    status: TicketStatus = TicketStatus.DIAGNOSED
    recommended_part_name: str = ""
    recommended_part_number: str = ""
    manual: ManualReference | None = None
    part_listings: list[PartListing] = Field(default_factory=list)
    cost_comparison: CostComparison | None = None
    photo_urls: list[str] = Field(default_factory=list)
    transcript: str = ""
    verified_part_number: str | None = None
    verified_part_note: str | None = None
    verified_by_photo: bool = False
    verified_photo_url: str | None = None
    operator_note: str | None = None
    repair_summary: RepairSummary | None = None
    trace_path: str | None = None
    created_at: datetime
    updated_at: datetime


class TicketCreateRequest(BaseModel):
    intake_id: str
    device_name: str
    device_model: str = ""
    fault_summary: str
    safety_status: SafetyStatus
    safety_flags: list[str] = Field(default_factory=list)
    recommended_part_name: str = ""
    recommended_part_number: str = ""
    manual: ManualReference | None = None
    part_listings: list[PartListing] = Field(default_factory=list)
    cost_comparison: CostComparison | None = None
    photo_urls: list[str] = Field(default_factory=list)
    transcript: str = ""
    operator_note: str | None = None


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatus
    operator_note: str | None = None


class PartVerifyRequest(BaseModel):
    part_number: str | None = None
    note: str | None = None
    verified_by_photo: bool = False


class ServiceCheck(BaseModel):
    name: str
    ok: bool
    detail: str


class PreflightStatus(BaseModel):
    ready: bool
    services: list[ServiceCheck] = Field(default_factory=list)


class RuaTelemetry(BaseModel):
    connected: bool
    server_url: str
    viewer_url: str
    active_ticket_id: str | None = None
    running: bool = False
    phase: str = "idle"
    cameras: list[str] = Field(default_factory=list)
    arm_name: str | None = None
    joint_positions: dict[str, float] = Field(default_factory=dict)
    sim_status: dict[str, Any] = Field(default_factory=dict)
    supervisor_log: str = ""
    error: str | None = None
