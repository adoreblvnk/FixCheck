import uuid
from typing import List, Optional
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import Settings, get_settings
from backend.schemas import (
    DiagnoseResponse,
    KioskExecuteResponse,
    RuaStatusResponse,
    SafetyStatus,
    Ticket,
    TicketCreateRequest,
    TicketStatus,
    TicketUpdateRequest,
    X402OrderRequest,
    X402OrderResponse,
)
from backend.services.exa_pricing import fetch_bom_pricing
from backend.services.guardrails import evaluate_safety_guardrails
from backend.services.model import run_diagnosis_model
from backend.services.rua_client import get_recovery_trajectory, get_rua_status
from backend.services.tickets import TicketStore
from backend.services.vision import extract_visual_signals
from backend.services.x402 import build_payment_requirement, settle_x402_order

app = FastAPI(
    title="FixCheck API",
    version="0.1.0",
    description="Shared FastAPI backend for FixCheck Consumer Phone App and Kiosk Operator Dashboard.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_ticket_store(settings: Settings = Depends(get_settings)) -> TicketStore:
    return TicketStore(settings.tickets_db_path)


@app.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "adaption_configured": bool(settings.adaption_api_key),
        "exa_configured": bool(settings.exa_api_key),
        "x402_network": settings.x402_network,
    }


@app.post("/api/diagnose", response_model=DiagnoseResponse)
async def diagnose_device(
    description: str = Form(..., min_length=1),
    language: Optional[str] = Form(default=None),
    device_type: Optional[str] = Form(default=None),
    image: Optional[UploadFile] = File(default=None),
    settings: Settings = Depends(get_settings),
) -> DiagnoseResponse:
    image_bytes: Optional[bytes] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None

    if image is not None:
        image_bytes = await image.read()
        filename = image.filename
        content_type = image.content_type

    visual_signals = extract_visual_signals(
        image_bytes=image_bytes,
        filename=filename,
        content_type=content_type,
        description=description,
    )

    model_output = await run_diagnosis_model(
        settings=settings,
        description=description,
        language_hint=language,
        visual_signals=visual_signals,
        device_type=device_type,
    )

    final_status, safety_flags, safety_message, final_steps = evaluate_safety_guardrails(
        description=description,
        visual_signals=visual_signals,
        model_suggested_status=model_output.get("safety_status", SafetyStatus.SAFE_DIY),
        model_steps=model_output.get("steps", []),
    )

    bom = []
    if final_status == SafetyStatus.SAFE_DIY:
        parts = model_output.get("parts_needed", [])
        bom = await fetch_bom_pricing(settings, parts)

    return DiagnoseResponse(
        diagnosis_id=f"diag_{uuid.uuid4().hex[:10]}",
        device_summary=model_output.get("device_summary", "Consumer Electronics Device"),
        detected_language=model_output.get("detected_language", "en"),
        visual_signals=visual_signals,
        safety_status=final_status,
        safety_flags=safety_flags,
        safety_message=safety_message,
        steps=final_steps,
        bom=bom,
        model_source=model_output.get("model_source", "local-fallback"),
    )


@app.post("/api/orders/x402", response_model=X402OrderResponse)
def create_x402_order(
    order: X402OrderRequest,
    x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
    settings: Settings = Depends(get_settings),
):
    if not order.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must contain at least one BOM item.",
        )

    if not x_payment:
        requirement = build_payment_requirement(settings, order)
        return JSONResponse(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            content={
                "error": "Payment Required",
                "x402_version": 1,
                "payment_requirements": requirement.model_dump(),
            },
        )

    return settle_x402_order(settings, order, x_payment)


@app.post("/api/tickets", response_model=Ticket, status_code=status.HTTP_201_CREATED)
def create_ticket(
    req: TicketCreateRequest,
    store: TicketStore = Depends(get_ticket_store),
) -> Ticket:
    return store.create(req)


@app.get("/api/tickets", response_model=List[Ticket])
def list_tickets(
    ticket_status: Optional[TicketStatus] = None,
    client_id: Optional[str] = None,
    lookup: Optional[str] = None,
    store: TicketStore = Depends(get_ticket_store),
) -> List[Ticket]:
    return store.list_tickets(status=ticket_status, client_id=client_id, lookup=lookup)


@app.patch("/api/tickets/{ticket_id}", response_model=Ticket)
def update_ticket(
    ticket_id: str,
    req: TicketUpdateRequest,
    store: TicketStore = Depends(get_ticket_store),
) -> Ticket:
    updated = store.update(ticket_id, req)
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return updated


@app.get("/api/kiosk/rua/status", response_model=RuaStatusResponse)
async def kiosk_rua_status(
    settings: Settings = Depends(get_settings),
) -> RuaStatusResponse:
    return await get_rua_status(settings)


@app.post("/api/kiosk/tickets/{ticket_id}/execute", response_model=KioskExecuteResponse)
async def kiosk_execute_so101(
    ticket_id: str,
    store: TicketStore = Depends(get_ticket_store),
    settings: Settings = Depends(get_settings),
) -> KioskExecuteResponse:
    rua_status = await get_rua_status(settings)
    note = (
        "SO-101 LIVE RUA recovery sequence started"
        if rua_status.connected
        else "SO-101 simulated 6-DOF recovery sequence started"
    )
    updated = store.update(
        ticket_id,
        TicketUpdateRequest(status=TicketStatus.IN_PROGRESS, operator_note=note),
    )
    if updated is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    return KioskExecuteResponse(
        ticket=updated,
        mode=rua_status.mode,
        rua_connected=rua_status.connected,
        trajectory=get_recovery_trajectory(),
    )
