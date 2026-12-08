from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class SafetyStatus(str, Enum):
    SAFE_DIY = "SAFE_DIY"
    HAZARD_BLOCKED = "HAZARD_BLOCKED"
    KIOSK_REQUIRED = "KIOSK_REQUIRED"


class TicketStatus(str, Enum):
    QUEUED = "QUEUED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"


class VisualSignals(BaseModel):
    filename: Optional[str] = None
    content_type: Optional[str] = None
    size_bytes: int = 0
    detected_leds: List[str] = Field(default_factory=list)
    visual_hazards: List[str] = Field(default_factory=list)
    notes: str = ""


class BOMItem(BaseModel):
    part_name: str
    qty: int = 1
    estimated_sgd: float
    source_name: str
    source_url: str
    in_stock_hint: str = "Check availability"


class DiagnoseResponse(BaseModel):
    diagnosis_id: str
    device_summary: str
    detected_language: str
    visual_signals: VisualSignals
    safety_status: SafetyStatus
    safety_flags: List[str] = Field(default_factory=list)
    safety_message: str
    steps: List[str] = Field(default_factory=list)
    bom: List[BOMItem] = Field(default_factory=list)
    model_source: str


class X402OrderRequest(BaseModel):
    diagnosis_id: str
    items: List[BOMItem]
    client_id: Optional[str] = None
    buyer_note: Optional[str] = None


class X402PaymentRequirement(BaseModel):
    scheme: str = "exact"
    network: str
    asset: str
    amount_usdc: str
    amount_sgd: float
    pay_to: str
    facilitator_url: str
    resource: str
    description: str


class X402OrderResponse(BaseModel):
    order_id: str
    diagnosis_id: str
    status: str
    total_sgd: float
    total_usdc: str
    tx_reference: str
    items: List[BOMItem]
    created_at: datetime


class TicketCreateRequest(BaseModel):
    diagnosis_id: str
    device_summary: str
    detected_language: str = "en"
    safety_status: SafetyStatus = SafetyStatus.KIOSK_REQUIRED
    safety_flags: List[str] = Field(default_factory=list)
    client_id: Optional[str] = None
    customer_contact: Optional[str] = None
    user_notes: Optional[str] = None
    kiosk_location: str = "HackRift Main Kiosk (SO-101)"


class TicketUpdateRequest(BaseModel):
    status: TicketStatus
    operator_note: Optional[str] = None


class Ticket(BaseModel):
    ticket_id: str
    diagnosis_id: str
    device_summary: str
    detected_language: str
    safety_status: SafetyStatus
    safety_flags: List[str] = Field(default_factory=list)
    client_id: Optional[str] = None
    customer_contact: Optional[str] = None
    user_notes: Optional[str] = None
    kiosk_location: str
    status: TicketStatus = TicketStatus.QUEUED
    operator_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class RuaStatusResponse(BaseModel):
    connected: bool
    mode: str
    server_url: str
    viewer_url: str
    measured_joints: List[float] = Field(default_factory=list)


class SO101PoseStep(BaseModel):
    phase: str
    description: str
    joints_deg: List[float]


class KioskExecuteResponse(BaseModel):
    ticket: Ticket
    mode: str
    rua_connected: bool
    trajectory: List[SO101PoseStep]

