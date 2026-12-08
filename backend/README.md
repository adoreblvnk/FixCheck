# FixCheck FastAPI Backend

Shared API for the Consumer Phone App and Kiosk Operator Dashboard (`SO-101`).

## Run & Test

```powershell
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **Tests:** `pytest -v`

## Environment (`.env`)

All external integrations fall back cleanly to local deterministic mode if keys are unset:

- `ADAPTION_API_KEY`, `ADAPTION_BASE_URL`, `ADAPTION_MODEL` — Adaption-hosted `gemma-3-4b-it` endpoint
- `EXA_API_KEY` — Live Singapore BOM parts pricing lookup
- `EVM_ADDRESS`, `FACILITATOR_URL` — `x402` payment target (`base-sepolia` / `USDC`)

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service & integration readiness status |
| `POST` | `/api/diagnose` | Multipart form (`description`, optional `image`, `language`, `device_type`) -> vision cues, model triage, deterministic safety guardrails (`SAFE_DIY` / `HAZARD_BLOCKED` / `KIOSK_REQUIRED`), and `Exa` BOM |
| `POST` | `/api/orders/x402` | `x402` checkout: returns `402 Payment Required` without `X-PAYMENT` header; settles order (`200`) when `X-PAYMENT` is provided |
| `POST` | `/api/tickets` | Submit a repair ticket to the kiosk queue (`QUEUED`) |
| `GET` | `/api/tickets` | List tickets (optional `?ticket_status=QUEUED|IN_PROGRESS|COMPLETED`) |
| `PATCH` | `/api/tickets/{ticket_id}` | Update ticket status & `operator_note` from the kiosk dashboard |
