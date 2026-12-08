import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from backend.schemas import (
    Ticket,
    TicketCreateRequest,
    TicketStatus,
    TicketUpdateRequest,
)

_LOCK = threading.Lock()


class TicketStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.db_path.exists():
            self.db_path.write_text("[]", encoding="utf-8")

    def _read_all(self) -> List[Ticket]:
        raw = self.db_path.read_text(encoding="utf-8")
        data = json.loads(raw or "[]")
        return [Ticket.model_validate(item) for item in data]

    def _write_all(self, tickets: List[Ticket]) -> None:
        payload = [t.model_dump(mode="json") for t in tickets]
        self.db_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def create(self, req: TicketCreateRequest) -> Ticket:
        now = datetime.now(timezone.utc)
        ticket = Ticket(
            ticket_id=f"tkt_{uuid.uuid4().hex[:8]}",
            diagnosis_id=req.diagnosis_id,
            device_summary=req.device_summary,
            detected_language=req.detected_language,
            safety_status=req.safety_status,
            safety_flags=req.safety_flags,
            client_id=req.client_id,
            customer_contact=req.customer_contact,
            user_notes=req.user_notes,
            kiosk_location=req.kiosk_location,
            status=TicketStatus.QUEUED,
            created_at=now,
            updated_at=now,
        )
        with _LOCK:
            tickets = self._read_all()
            tickets.insert(0, ticket)
            self._write_all(tickets)
        return ticket

    def list_tickets(
        self,
        status: Optional[TicketStatus] = None,
        client_id: Optional[str] = None,
        lookup: Optional[str] = None,
    ) -> List[Ticket]:
        with _LOCK:
            tickets = self._read_all()
        if status is not None:
            tickets = [t for t in tickets if t.status == status]
        if lookup:
            q = lookup.strip().lower()
            tickets = [
                t
                for t in tickets
                if t.ticket_id.lower() == q
                or (t.customer_contact and q in t.customer_contact.lower())
            ]
        elif client_id:
            tickets = [t for t in tickets if t.client_id == client_id]
        return tickets

    def update(self, ticket_id: str, req: TicketUpdateRequest) -> Optional[Ticket]:
        with _LOCK:
            tickets = self._read_all()
            for idx, ticket in enumerate(tickets):
                if ticket.ticket_id == ticket_id:
                    updated = ticket.model_copy(
                        update={
                            "status": req.status,
                            "operator_note": req.operator_note
                            if req.operator_note is not None
                            else ticket.operator_note,
                            "updated_at": datetime.now(timezone.utc),
                        }
                    )
                    tickets[idx] = updated
                    self._write_all(tickets)
                    return updated
        return None
