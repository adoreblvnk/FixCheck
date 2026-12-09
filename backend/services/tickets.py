from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from backend.schemas import (
    RepairSummary,
    Ticket,
    TicketCreateRequest,
    TicketStatus,
)

VALID_TRANSITIONS: dict[TicketStatus, set[TicketStatus]] = {
    TicketStatus.DIAGNOSED: {TicketStatus.PARTS_ORDERED},
    TicketStatus.PARTS_ORDERED: {TicketStatus.PARTS_READY},
    TicketStatus.PARTS_READY: {TicketStatus.REPAIRING},
    TicketStatus.REPAIRING: {TicketStatus.COMPLETED, TicketStatus.FAILED},
    TicketStatus.FAILED: {TicketStatus.PARTS_READY},
    TicketStatus.COMPLETED: set(),
}

VERIFY_ALLOWED_STATUSES: set[TicketStatus] = {
    TicketStatus.DIAGNOSED,
    TicketStatus.PARTS_ORDERED,
    TicketStatus.FAILED,
    TicketStatus.PARTS_READY,
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_part_code(value: str) -> str:
    return "".join(ch for ch in value.upper() if ch.isalnum())


class TicketStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    safety_status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tickets_status_updated ON tickets (status, updated_at DESC)"
            )

    def _save(self, ticket: Ticket) -> Ticket:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tickets (ticket_id, status, safety_status, created_at, updated_at, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticket_id) DO UPDATE SET
                    status = excluded.status,
                    safety_status = excluded.safety_status,
                    updated_at = excluded.updated_at,
                    payload = excluded.payload
                """,
                (
                    ticket.ticket_id,
                    ticket.status.value,
                    ticket.safety_status.value,
                    ticket.created_at.isoformat(),
                    ticket.updated_at.isoformat(),
                    ticket.model_dump_json(),
                ),
            )
        return ticket

    def create(self, req: TicketCreateRequest) -> Ticket:
        now = _now()
        ticket_id = f"FC-{uuid.uuid4().hex[:8].upper()}"
        ticket = Ticket(
            ticket_id=ticket_id,
            intake_id=req.intake_id,
            device_name=req.device_name,
            device_model=req.device_model,
            fault_summary=req.fault_summary,
            safety_status=req.safety_status,
            safety_flags=req.safety_flags,
            status=TicketStatus.DIAGNOSED,
            recommended_part_name=req.recommended_part_name,
            recommended_part_number=req.recommended_part_number,
            manual=req.manual,
            part_listings=req.part_listings,
            cost_comparison=req.cost_comparison,
            photo_urls=req.photo_urls,
            transcript=req.transcript,
            operator_note=req.operator_note,
            created_at=now,
            updated_at=now,
        )
        return self._save(ticket)

    def list_all(self, status: TicketStatus | None = None) -> list[Ticket]:
        with self._connect() as conn:
            if status is not None:
                rows = conn.execute(
                    "SELECT payload FROM tickets WHERE status = ? ORDER BY updated_at DESC",
                    (status.value,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload FROM tickets ORDER BY updated_at DESC"
                ).fetchall()
        return [Ticket.model_validate_json(row["payload"]) for row in rows]

    def get(self, ticket_id: str) -> Ticket | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload FROM tickets WHERE ticket_id = ?",
                (ticket_id,),
            ).fetchone()
        if row is None:
            return None
        return Ticket.model_validate_json(row["payload"])

    def update_status(
        self,
        ticket_id: str,
        target_status: TicketStatus,
        operator_note: str | None = None,
    ) -> Ticket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found.")

        if target_status != ticket.status:
            allowed = VALID_TRANSITIONS.get(ticket.status, set())
            if target_status not in allowed:
                allowed_names = ", ".join(sorted(s.value for s in allowed)) or "none"
                raise ValueError(
                    f"Invalid ticket transition {ticket.status.value} -> {target_status.value}. "
                    f"Allowed next states: {allowed_names}."
                )
            ticket.status = target_status

        if operator_note is not None:
            ticket.operator_note = operator_note
        ticket.updated_at = _now()
        return self._save(ticket)

    def verify_part(
        self,
        ticket_id: str,
        *,
        part_number: str | None = None,
        note: str | None = None,
        verified_by_photo: bool = False,
        verified_photo_url: str | None = None,
    ) -> Ticket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found.")

        if ticket.status not in VERIFY_ALLOWED_STATUSES:
            raise ValueError(
                f"Cannot verify part when ticket is {ticket.status.value}."
            )

        clean_pn = (part_number or "").strip() or None
        if not clean_pn and not verified_by_photo:
            raise ValueError("Provide a part number or arrived-part verification photo.")

        expected_pn = (ticket.recommended_part_number or "").strip()
        if clean_pn and expected_pn and not verified_by_photo:
            norm_in = _normalize_part_code(clean_pn)
            norm_exp = _normalize_part_code(expected_pn)
            if norm_in and norm_exp and norm_in not in norm_exp and norm_exp not in norm_in:
                raise ValueError(
                    f"Part number '{clean_pn}' does not match expected '{expected_pn}'."
                )

        ticket.verified_part_number = clean_pn or expected_pn or None
        ticket.verified_part_note = (note or "").strip() or ticket.verified_part_note
        ticket.verified_by_photo = bool(verified_by_photo)
        if verified_photo_url:
            ticket.verified_photo_url = verified_photo_url
        ticket.status = TicketStatus.PARTS_READY
        ticket.updated_at = _now()
        return self._save(ticket)

    def complete_repair(
        self,
        ticket_id: str,
        *,
        repair_summary: RepairSummary,
        trace_path: str,
    ) -> Ticket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found.")
        ticket.repair_summary = repair_summary
        ticket.trace_path = trace_path
        ticket.status = TicketStatus.COMPLETED
        ticket.updated_at = _now()
        return self._save(ticket)

    def fail_repair(
        self,
        ticket_id: str,
        *,
        error_note: str,
        trace_path: str | None = None,
    ) -> Ticket:
        ticket = self.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found.")
        ticket.operator_note = error_note
        if trace_path:
            ticket.trace_path = trace_path
        ticket.status = TicketStatus.FAILED
        ticket.updated_at = _now()
        return self._save(ticket)
