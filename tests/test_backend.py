from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings, get_settings
from backend.main import app, get_ticket_store
from backend.schemas import SafetyStatus, TicketStatus
from backend.services.guardrails import evaluate_safety
from backend.services.tickets import TicketStore


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        adaption_api_key="test-adaption-key",
        exa_api_key="test-exa-key",
        gemini_api_key="test-gemini-key",
        tickets_db_path=tmp_path / "tickets.db",
        uploads_dir=tmp_path / "uploads",
        traces_dir=tmp_path / "traces",
        samples_dir=Path("samples/laptop"),
    )


@pytest.fixture
def client(test_settings: Settings):
    store = TicketStore(test_settings.tickets_db_path)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_ticket_store] = lambda: store
    try:
        with TestClient(app) as tc:
            yield tc
    finally:
        app.dependency_overrides.clear()


def test_fail_fast_missing_keys():
    broken = Settings(
        _env_file=None,  # type: ignore[call-arg]
        adaption_api_key="",
        exa_api_key="",
        gemini_api_key="",
    )
    with pytest.raises(RuntimeError) as exc_info:
        broken.validate_required_keys()
    msg = str(exc_info.value)
    assert "ADAPTION_API_KEY" in msg
    assert "EXA_API_KEY" in msg
    assert "GEMINI_API_KEY" in msg


def test_health(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "FixCheck"
    assert body["adaption_model"] == "gemma-4-31b-it"


@pytest.mark.parametrize(
    "transcript,fault,hazards",
    [
        ("Customer says trackpad is lifting and battery is swollen", "Swollen battery", []),
        ("Laptop smells like smoke near battery", "Thermal venting", ["thermal runaway"]),
        ("Exposed AC mains capacitor scorched mains", "Scorched mains board", []),
        ("Looks fine", "Battery pack expanding", ["bulging cell"]),
    ],
)
def test_guardrails_fail_closed_on_hazards(transcript: str, fault: str, hazards: list[str]):
    status, flags, needs_more, retake = evaluate_safety(
        transcript=transcript,
        device_name="Framework Laptop 13",
        device_model="13th Gen",
        fault_summary=fault,
        confidence=0.92,
        needs_more_info=False,
        retake_prompt=None,
        hazard_indicators=hazards,
    )
    assert status == SafetyStatus.HAZARD
    assert "ROBOT_EXTRACTION_REQUIRED" in flags
    assert needs_more is False
    assert retake is None


@pytest.mark.parametrize(
    "device,fault,confidence,needs_more",
    [
        ("Framework Laptop 13", "Dead USB-C port", 0.42, False),
        ("Unknown", "Unclear", 0.85, False),
        ("Framework Laptop 13", "Keyboard backlight dim", 0.88, True),
    ],
)
def test_guardrails_fail_closed_on_unclear_or_low_confidence(
    device: str,
    fault: str,
    confidence: float,
    needs_more: bool,
):
    status, flags, out_needs_more, retake = evaluate_safety(
        transcript="Not sure what is wrong",
        device_name=device,
        device_model="",
        fault_summary=fault,
        confidence=confidence,
        needs_more_info=needs_more,
        retake_prompt=None,
        hazard_indicators=[],
    )
    assert status == SafetyStatus.NEEDS_MORE_INFO
    assert "INSUFFICIENT_DIAGNOSTIC_EVIDENCE" in flags
    assert out_needs_more is True
    assert retake is not None and len(retake) > 10


def test_guardrails_allow_safe_repair():
    status, flags, needs_more, retake = evaluate_safety(
        transcript="Spacebar keycap snapped off cleanly on Framework Laptop 13",
        device_name="Framework Laptop 13",
        device_model="AMD 7040",
        fault_summary="Broken keyboard input cover",
        confidence=0.91,
        needs_more_info=False,
        retake_prompt=None,
        hazard_indicators=[],
    )
    assert status == SafetyStatus.SAFE_REPAIR
    assert flags == []
    assert needs_more is False
    assert retake is None


def test_sqlite_ticket_lifecycle_and_part_verification(client: TestClient, test_settings: Settings):
    create_resp = client.post(
        "/api/tickets",
        json={
            "intake_id": "IN-12345678",
            "device_name": "Framework Laptop 13",
            "device_model": "13th Gen",
            "fault_summary": "Swollen 55Wh Li-ion battery",
            "safety_status": SafetyStatus.HAZARD.value,
            "safety_flags": ["SWOLLEN_LI_ION_BATTERY", "ROBOT_EXTRACTION_REQUIRED"],
            "recommended_part_name": "Framework Laptop 13 Battery 55Wh",
            "recommended_part_number": "FRANBBAT01",
            "transcript": "Trackpad lifting, swollen battery.",
        },
    )
    assert create_resp.status_code == 201
    ticket = create_resp.json()
    ticket_id = ticket["ticket_id"]
    assert ticket["status"] == TicketStatus.DIAGNOSED.value

    # Invalid jump DIAGNOSED -> REPAIRING must fail with 409
    bad_jump = client.patch(
        f"/api/tickets/{ticket_id}/status",
        json={"status": TicketStatus.REPAIRING.value},
    )
    assert bad_jump.status_code == 409

    # Valid transition DIAGNOSED -> PARTS_ORDERED
    ordered = client.patch(
        f"/api/tickets/{ticket_id}/status",
        json={"status": TicketStatus.PARTS_ORDERED.value, "operator_note": "Ordered from Carousell"},
    )
    assert ordered.status_code == 200
    assert ordered.json()["status"] == TicketStatus.PARTS_ORDERED.value

    # Wrong part number must be rejected
    wrong_part = client.post(
        f"/api/tickets/{ticket_id}/verify-part",
        json={"part_number": "WRONG-SKU-999", "note": "Arrived box"},
    )
    assert wrong_part.status_code == 400

    # Matching part number transitions to PARTS_READY
    verified = client.post(
        f"/api/tickets/{ticket_id}/verify-part",
        json={"part_number": "FRANBBAT01", "note": "Sealed 55Wh pack verified"},
    )
    assert verified.status_code == 200
    v_body = verified.json()
    assert v_body["status"] == TicketStatus.PARTS_READY.value
    assert v_body["verified_part_number"] == "FRANBBAT01"

    # Persistence check across fresh TicketStore instance on same SQLite DB
    reloaded = TicketStore(test_settings.tickets_db_path).get(ticket_id)
    assert reloaded is not None
    assert reloaded.status == TicketStatus.PARTS_READY
    assert reloaded.verified_part_number == "FRANBBAT01"

    # Transition to REPAIRING -> FAILED -> PARTS_READY (retry path)
    rep = client.patch(
        f"/api/tickets/{ticket_id}/status",
        json={"status": TicketStatus.REPAIRING.value},
    )
    assert rep.status_code == 200
    failed = client.patch(
        f"/api/tickets/{ticket_id}/status",
        json={"status": TicketStatus.FAILED.value, "operator_note": "Stopped by operator"},
    )
    assert failed.status_code == 200
    retry = client.patch(
        f"/api/tickets/{ticket_id}/status",
        json={"status": TicketStatus.PARTS_READY.value},
    )
    assert retry.status_code == 200
    assert retry.json()["status"] == TicketStatus.PARTS_READY.value


def test_samples_listing_and_serving(client: TestClient):
    resp = client.get("/api/samples")
    assert resp.status_code == 200
    samples = resp.json()["samples"]
    names = [s["filename"] for s in samples]
    assert "framework-swollen-1.jpg" in names
    assert "framework-swollen-2.jpg" in names
    assert "voice-note.m4a" in names

    img_resp = client.get("/api/samples/framework-swollen-1.jpg")
    assert img_resp.status_code == 200
    assert len(img_resp.content) > 1000

    missing_resp = client.get("/api/samples/does-not-exist.jpg")
    assert missing_resp.status_code == 404
