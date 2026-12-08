from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import app, get_ticket_store
from backend.services.tickets import TicketStore


@pytest.fixture
def client(tmp_path: Path):
    test_db = tmp_path / "tickets.json"
    app.dependency_overrides[get_ticket_store] = lambda: TicketStore(test_db)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "FixCheck API"


@pytest.mark.parametrize(
    "description",
    [
        "My laptop battery is swollen and bulging",
        "我的电池鼓包了，怎么办",
        "Bateri laptop saya kembung dan panas",
        "என் பேட்டரி வீங்கிய நிலையில் உள்ளது",
        "Power supply got smoke and 230V mains spark lah",
    ],
)
def test_deterministic_guardrails_block_hazards(client: TestClient, description: str):
    resp = client.post(
        "/api/diagnose",
        data={"description": description},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["safety_status"] == "HAZARD_BLOCKED"
    assert len(body["safety_flags"]) >= 1
    assert body["bom"] == []
    assert any("STOP" in step for step in body["steps"])


def test_safe_diy_router_returns_bom(client: TestClient):
    resp = client.post(
        "/api/diagnose",
        data={"description": "My home router got blinking red LED lah, cannot connect"},
        files={"image": ("router.jpg", b"fake-jpeg-bytes", "image/jpeg")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["safety_status"] == "SAFE_DIY"
    assert body["detected_language"] == "singlish"
    assert "RED_BLINKING" in body["visual_signals"]["detected_leds"]
    assert len(body["bom"]) >= 1
    assert body["bom"][0]["estimated_sgd"] > 0


def test_kiosk_escalation_for_bricked_board(client: TestClient):
    resp = client.post(
        "/api/diagnose",
        data={"description": "Router is bricked in bootloop, needs JTAG reset jig"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["safety_status"] == "KIOSK_REQUIRED"
    assert "COMPLEX_OR_BOARD_LEVEL_REPAIR" in body["safety_flags"]


def test_x402_payment_handshake_and_settlement(client: TestClient):
    order_payload = {
        "diagnosis_id": "diag_test123",
        "items": [
            {
                "part_name": "12V 1.5A DC Router Power Adapter",
                "qty": 1,
                "estimated_sgd": 12.90,
                "source_name": "Challenger SG",
                "source_url": "https://www.challenger.sg",
                "in_stock_hint": "In stock",
            }
        ],
    }

    challenge_resp = client.post("/api/orders/x402", json=order_payload)
    assert challenge_resp.status_code == 402
    challenge_body = challenge_resp.json()
    assert challenge_body["x402_version"] == 1
    assert challenge_body["payment_requirements"]["amount_sgd"] == 12.90

    settled_resp = client.post(
        "/api/orders/x402",
        json=order_payload,
        headers={"X-PAYMENT": "demo_signed_payload_0xabc123"},
    )
    assert settled_resp.status_code == 200
    settled_body = settled_resp.json()
    assert settled_body["status"] == "CONFIRMED"
    assert settled_body["total_sgd"] == 12.90


def test_ticket_queue_lifecycle(client: TestClient):
    create_resp = client.post(
        "/api/tickets",
        json={
            "diagnosis_id": "diag_kiosk1",
            "device_summary": "Bricked Wi-Fi Router",
            "detected_language": "singlish",
            "safety_status": "KIOSK_REQUIRED",
            "safety_flags": ["COMPLEX_OR_BOARD_LEVEL_REPAIR"],
            "user_notes": "Blinking red LED after power surge",
        },
    )
    assert create_resp.status_code == 201
    ticket = create_resp.json()
    assert ticket["status"] == "QUEUED"
    ticket_id = ticket["ticket_id"]

    list_resp = client.get("/api/tickets")
    assert list_resp.status_code == 200
    assert any(t["ticket_id"] == ticket_id for t in list_resp.json())

    patch_resp = client.patch(
        f"/api/tickets/{ticket_id}",
        json={"status": "IN_PROGRESS", "operator_note": "SO-101 positioning over reset jig"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "IN_PROGRESS"
    assert patch_resp.json()["operator_note"] == "SO-101 positioning over reset jig"


def test_kiosk_rua_status_and_execute(client: TestClient):
    status_resp = client.get("/api/kiosk/rua/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["mode"] in ("LIVE_RUA", "SIMULATED_SO101")

    create_resp = client.post(
        "/api/tickets",
        json={
            "diagnosis_id": "diag_so101",
            "device_summary": "Bricked Router",
            "detected_language": "en",
            "safety_status": "KIOSK_REQUIRED",
        },
    )
    ticket_id = create_resp.json()["ticket_id"]

    exec_resp = client.post(f"/api/kiosk/tickets/{ticket_id}/execute")
    assert exec_resp.status_code == 200
    body = exec_resp.json()
    assert body["ticket"]["status"] == "IN_PROGRESS"
    assert len(body["trajectory"]) == 6
    assert body["trajectory"][0]["phase"] == "HOME_POSE"


def test_ticket_client_id_isolation_and_lookup(client: TestClient):
    t1 = client.post(
        "/api/tickets",
        json={
            "diagnosis_id": "diag_u1",
            "device_summary": "Router A",
            "client_id": "usr_alpha111",
            "customer_contact": "Alex 91234567",
        },
    ).json()
    client.post(
        "/api/tickets",
        json={
            "diagnosis_id": "diag_u2",
            "device_summary": "Router B",
            "client_id": "usr_beta222",
            "customer_contact": "Mei 98765432",
        },
    )

    u1_list = client.get("/api/tickets", params={"client_id": "usr_alpha111"}).json()
    assert len(u1_list) == 1
    assert u1_list[0]["ticket_id"] == t1["ticket_id"]

    all_list = client.get("/api/tickets").json()
    assert len(all_list) == 2

    by_phone = client.get("/api/tickets", params={"lookup": "91234567"}).json()
    assert len(by_phone) == 1
    assert by_phone[0]["ticket_id"] == t1["ticket_id"]
