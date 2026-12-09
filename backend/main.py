from __future__ import annotations

import asyncio
import json
import mimetypes
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from google import genai
from exa_py import Exa

from backend.config import Settings, get_settings
from backend.schemas import (
    IntakeResponse,
    PartVerifyRequest,
    PreflightStatus,
    RuaTelemetry,
    SafetyStatus,
    ServiceCheck,
    Ticket,
    TicketCreateRequest,
    TicketStatus,
    TicketStatusUpdateRequest,
)
from backend.services.audio import AudioTranscriptionError, transcribe_audio
from backend.services.diagnosis import DiagnosisError, diagnose_intake, verify_part_photo
from backend.services.exa_search import (
    ExaSearchError,
    build_cost_comparison,
    search_part_listings,
    search_service_manual,
)
from backend.services.guardrails import evaluate_safety
from backend.services.rua_runner import RuaRunner, RuaUnavailableError
from backend.services.tickets import TicketStore

_ticket_store_singleton: TicketStore | None = None
_rua_runner_singleton: RuaRunner | None = None


def get_ticket_store(settings: Settings = Depends(get_settings)) -> TicketStore:
    global _ticket_store_singleton
    if _ticket_store_singleton is None or _ticket_store_singleton.db_path != Path(settings.tickets_db_path):
        _ticket_store_singleton = TicketStore(settings.tickets_db_path)
    return _ticket_store_singleton


def get_rua_runner(
    settings: Settings = Depends(get_settings),
    store: TicketStore = Depends(get_ticket_store),
) -> RuaRunner:
    global _rua_runner_singleton
    if _rua_runner_singleton is None or _rua_runner_singleton.ticket_store is not store:
        _rua_runner_singleton = RuaRunner(settings, store)
    return _rua_runner_singleton


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.validate_required_keys()
    settings.tickets_db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    settings.traces_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="FixCheck", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    return {
        "status": "ok",
        "service": settings.app_name,
        "adaption_model": settings.adaption_model,
        "gemini_model": settings.gemini_transcription_model,
        "rua_server_url": settings.hebbian_rua_server_url,
    }


async def _check_adaption(settings: Settings) -> ServiceCheck:
    if not settings.adaption_api_key.strip():
        return ServiceCheck(name="adaption", ok=False, detail="ADAPTION_API_KEY missing")
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(
                f"{settings.adaption_base_url.rstrip('/')}/models",
                headers={"Authorization": f"Bearer {settings.adaption_api_key}"},
            )
        if resp.status_code < 400:
            return ServiceCheck(name="adaption", ok=True, detail=settings.adaption_model)
        return ServiceCheck(name="adaption", ok=False, detail=f"HTTP {resp.status_code}")
    except Exception as exc:
        return ServiceCheck(name="adaption", ok=False, detail=str(exc))


async def _check_gemini(settings: Settings) -> ServiceCheck:
    if not settings.gemini_api_key.strip():
        return ServiceCheck(name="gemini", ok=False, detail="GEMINI_API_KEY missing")
    try:
        def _ping() -> str:
            client = genai.Client(api_key=settings.gemini_api_key)
            model = client.models.get(model=settings.gemini_transcription_model)
            return getattr(model, "name", settings.gemini_transcription_model)

        model_name = await asyncio.to_thread(_ping)
        return ServiceCheck(name="gemini", ok=True, detail=model_name)
    except Exception as exc:
        return ServiceCheck(name="gemini", ok=False, detail=str(exc))


async def _check_exa(settings: Settings) -> ServiceCheck:
    if not settings.exa_api_key.strip():
        return ServiceCheck(name="exa", ok=False, detail="EXA_API_KEY missing")
    try:
        def _ping() -> int:
            exa = Exa(api_key=settings.exa_api_key)
            res = exa.search("Framework Laptop 13", num_results=1)
            return len(res.results)

        count = await asyncio.to_thread(_ping)
        return ServiceCheck(name="exa", ok=True, detail=f"live ({count} result)")
    except Exception as exc:
        return ServiceCheck(name="exa", ok=False, detail=str(exc))


async def _check_rua_and_sim(settings: Settings) -> ServiceCheck:
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            rua_resp = await client.get(f"{settings.hebbian_rua_server_url.rstrip('/')}/state")
            sim_resp = await client.get(f"{settings.sim_control_url.rstrip('/')}/status")
        if rua_resp.status_code < 400 and sim_resp.status_code < 400:
            sim_data = sim_resp.json()
            scene = sim_data.get("scene", "ready")
            return ServiceCheck(name="rua", ok=True, detail=f"connected ({scene})")
        return ServiceCheck(
            name="rua",
            ok=False,
            detail=f"rua={rua_resp.status_code}, sim={sim_resp.status_code}",
        )
    except Exception as exc:
        return ServiceCheck(name="rua", ok=False, detail=str(exc))


@app.get("/api/preflight", response_model=PreflightStatus)
async def preflight(settings: Settings = Depends(get_settings)) -> PreflightStatus:
    checks = await asyncio.gather(
        _check_adaption(settings),
        _check_gemini(settings),
        _check_exa(settings),
        _check_rua_and_sim(settings),
    )
    return PreflightStatus(ready=all(c.ok for c in checks), services=list(checks))


@app.get("/api/samples")
def list_samples(settings: Settings = Depends(get_settings)) -> dict:
    samples_dir = Path(settings.samples_dir)
    if not samples_dir.exists():
        return {"samples": []}

    primary_samples = ["framework-swollen-1.jpg", "framework-swollen-2.jpg", "voice-note.m4a"]
    available = {p.name: p for p in samples_dir.iterdir() if p.is_file()}
    ordered_names = [n for n in primary_samples if n in available]
    if not ordered_names:
        ordered_names = sorted(available)
    items = []
    for name in ordered_names:
        path = available[name]
        mime, _ = mimetypes.guess_type(path.name)
        kind = "audio" if (mime or "").startswith("audio/") or path.suffix.lower() in {".m4a", ".wav", ".mp3", ".webm", ".ogg"} else "image"
        items.append(
            {
                "filename": path.name,
                "kind": kind,
                "mime_type": mime or "application/octet-stream",
                "url": f"/api/samples/{path.name}",
                "size_bytes": path.stat().st_size,
            }
        )
    return {"samples": items}


@app.get("/api/samples/{filename}")
def get_sample_file(filename: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    safe_name = Path(filename).name
    target = Path(settings.samples_dir) / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"Sample '{safe_name}' not found.")
    return FileResponse(target)


@app.get("/api/uploads/{filename}")
def get_upload_file(filename: str, settings: Settings = Depends(get_settings)) -> FileResponse:
    safe_name = Path(filename).name
    target = Path(settings.uploads_dir) / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"Upload '{safe_name}' not found.")
    return FileResponse(target)


def _sse_event(stage: str, payload: dict) -> str:
    data = json.dumps({"stage": stage, **payload})
    return f"event: {stage}\ndata: {data}\n\n"


async def _run_intake_pipeline(
    *,
    audio_bytes: bytes | None,
    audio_filename: str | None,
    text_note: str,
    photo_payloads: list[tuple[str, bytes]],
    settings: Settings,
    progress_queue: asyncio.Queue[tuple[str, dict]] | None = None,
) -> IntakeResponse:
    async def emit(stage: str, payload: dict) -> None:
        if progress_queue is not None:
            await progress_queue.put((stage, payload))

    intake_id = f"IN-{uuid.uuid4().hex[:8].upper()}"
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)

    photo_urls: list[str] = []
    raw_photos: list[bytes] = []
    for idx, (orig_name, content) in enumerate(photo_payloads, start=1):
        suffix = Path(orig_name or f"photo-{idx}.jpg").suffix.lower() or ".jpg"
        saved_name = f"{intake_id}-photo-{idx}{suffix}"
        (settings.uploads_dir / saved_name).write_bytes(content)
        photo_urls.append(f"/api/uploads/{saved_name}")
        raw_photos.append(content)

    loop = asyncio.get_running_loop()

    async def emit_log(stage: str, message: str) -> None:
        await emit("log", {"log_stage": stage, "message": message})

    def emit_log_sync(stage: str, message: str) -> None:
        if progress_queue is not None:
            loop.call_soon_threadsafe(
                progress_queue.put_nowait,
                ("log", {"log_stage": stage, "message": message}),
            )

    # Stage 1: Transcribe audio if provided
    transcript_parts: list[str] = []
    if audio_bytes:
        await emit("transcribing", {"message": "Transcribing voice note"})
        spoken = await transcribe_audio(audio_bytes, audio_filename or "voice.webm", settings)
        transcript_parts.append(spoken)
        await emit_log("transcribing", f'[Gemini] "{spoken}"')
    if text_note.strip():
        transcript_parts.append(text_note.strip())
    transcript = "\n".join(transcript_parts).strip()

    # Stage 2: Vision + fault diagnosis (with live reasoning stream)
    await emit("diagnosing", {"message": "Diagnosing device and fault", "transcript": transcript})
    await emit_log("diagnosing", f"[Adaption] {settings.adaption_model} · {len(raw_photos)} photo(s)")
    diag = await diagnose_intake(
        photos=raw_photos,
        transcript=transcript,
        settings=settings,
        on_log=(lambda line: emit_log("diagnosing", f"[Adaption] {line}")) if progress_queue is not None else None,
    )
    await emit_log(
        "diagnosing",
        f"[Adaption] Verdict: {diag.device_name} ({int(round(diag.confidence * 100))}%) · {diag.recommended_part_number or diag.recommended_part_name or diag.fault_category}",
    )
    if progress_queue is not None:
        await asyncio.sleep(2.0)

    # Stage 3 & 4: Service manual + replacement parts
    manual = None
    part_listings = []

    if not (diag.needs_more_info and diag.confidence < 0.4):
        await emit("searching_manual", {"message": f"Finding repair guide for {diag.device_name}"})
        manual = await search_service_manual(
            device_name=diag.device_name,
            device_model=diag.device_model,
            fault_summary=diag.fault_summary,
            diagnosis_steps=diag.repair_steps,
            settings=settings,
            on_log=(lambda line: emit_log_sync("searching_manual", line)) if progress_queue is not None else None,
        )
        if progress_queue is not None:
            await asyncio.sleep(1.0)

        await emit("searching_parts", {"message": "Searching replacement parts"})
        part_listings = await search_part_listings(
            device_name=diag.device_name,
            device_model=diag.device_model,
            part_name=diag.recommended_part_name,
            part_number=diag.recommended_part_number,
            settings=settings,
            on_log=(lambda line: emit_log_sync("searching_parts", line)) if progress_queue is not None else None,
        )

    # Stage 5: Deterministic fail-closed safety guardrails
    await emit("guardrails", {"message": "Checking safety guardrails"})
    safety_status, safety_flags, needs_more_info, retake_prompt = evaluate_safety(
        transcript=transcript,
        device_name=diag.device_name,
        device_model=diag.device_model,
        fault_summary=diag.fault_summary,
        confidence=diag.confidence,
        needs_more_info=diag.needs_more_info,
        retake_prompt=diag.retake_prompt,
        hazard_indicators=diag.hazard_indicators,
    )
    flag_summary = ", ".join(safety_flags[:3]) if safety_flags else "clear"
    await emit_log("guardrails", f"POLICY     {safety_status} ({flag_summary})")
    if progress_queue is not None:
        await asyncio.sleep(3.0)
    cost_comparison = build_cost_comparison(part_listings, diag.estimated_device_replacement_sgd)

    result = IntakeResponse(
        intake_id=intake_id,
        transcript=transcript,
        device_name=diag.device_name,
        device_model=diag.device_model,
        fault_summary=diag.fault_summary,
        confidence=diag.confidence,
        needs_more_info=needs_more_info,
        retake_prompt=retake_prompt,
        safety_status=safety_status,
        safety_flags=safety_flags,
        recommended_part_name=diag.recommended_part_name,
        recommended_part_number=diag.recommended_part_number,
        manual=manual,
        part_listings=part_listings,
        cost_comparison=cost_comparison,
        photo_urls=photo_urls,
        model_used=diag.model_used,
    )
    await emit("complete", {"result": result.model_dump(mode="json")})
    return result


@app.post("/api/intake", response_model=IntakeResponse)
async def create_intake(
    audio: UploadFile | None = File(default=None),
    text_note: str = Form(default=""),
    photos: list[UploadFile] = File(default=[]),
    stream: bool = Query(default=False),
    settings: Settings = Depends(get_settings),
):
    audio_bytes = await audio.read() if audio is not None else None
    audio_filename = audio.filename if audio is not None else None
    photo_payloads: list[tuple[str, bytes]] = []
    for photo in photos:
        data = await photo.read()
        if data:
            photo_payloads.append((photo.filename or "photo.jpg", data))

    if not audio_bytes and not text_note.strip() and not photo_payloads:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one photo, voice note, or text note.",
        )

    if not stream:
        try:
            return await _run_intake_pipeline(
                audio_bytes=audio_bytes,
                audio_filename=audio_filename,
                text_note=text_note,
                photo_payloads=photo_payloads,
                settings=settings,
            )
        except (AudioTranscriptionError, DiagnosisError, ExaSearchError) as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    queue: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()

    async def worker() -> None:
        try:
            await _run_intake_pipeline(
                audio_bytes=audio_bytes,
                audio_filename=audio_filename,
                text_note=text_note,
                photo_payloads=photo_payloads,
                settings=settings,
                progress_queue=queue,  # type: ignore[arg-type]
            )
        except Exception as exc:
            await queue.put(("error", {"detail": str(exc)}))
        finally:
            await queue.put(None)

    async def event_stream() -> AsyncIterator[str]:
        task = asyncio.create_task(worker())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                stage, payload = item
                yield _sse_event(stage, payload)
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/api/tickets", response_model=Ticket, status_code=201)
def create_ticket(
    req: TicketCreateRequest,
    store: TicketStore = Depends(get_ticket_store),
) -> Ticket:
    return store.create(req)


@app.get("/api/tickets", response_model=list[Ticket])
def list_tickets(
    status: TicketStatus | None = Query(default=None),
    store: TicketStore = Depends(get_ticket_store),
) -> list[Ticket]:
    return store.list_all(status=status)


@app.get("/api/tickets/{ticket_id}", response_model=Ticket)
def get_ticket(
    ticket_id: str,
    store: TicketStore = Depends(get_ticket_store),
) -> Ticket:
    ticket = store.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")
    return ticket


@app.patch("/api/tickets/{ticket_id}/status", response_model=Ticket)
def update_ticket_status(
    ticket_id: str,
    req: TicketStatusUpdateRequest,
    store: TicketStore = Depends(get_ticket_store),
) -> Ticket:
    try:
        return store.update_status(ticket_id, req.status, operator_note=req.operator_note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/verify-part", response_model=Ticket)
async def verify_ticket_part(
    ticket_id: str,
    request: Request,
    store: TicketStore = Depends(get_ticket_store),
    settings: Settings = Depends(get_settings),
) -> Ticket:
    ticket = store.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail=f"Ticket '{ticket_id}' not found.")

    content_type = request.headers.get("content-type", "").lower()
    part_number: str | None = None
    note: str | None = None
    verified_by_photo = False
    verified_photo_url: str | None = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        part_number = str(form.get("part_number") or "").strip() or None
        note = str(form.get("note") or "").strip() or None
        verified_by_photo = str(form.get("verified_by_photo") or "").lower() in {"true", "1", "yes"}
        photo_file = form.get("photo")
        if photo_file is not None and hasattr(photo_file, "read"):
            photo_bytes = await photo_file.read()
            if photo_bytes:
                try:
                    matches, vision_note = await verify_part_photo(
                        photo_bytes=photo_bytes,
                        expected_part_name=ticket.recommended_part_name,
                        expected_part_number=ticket.recommended_part_number,
                        settings=settings,
                    )
                except DiagnosisError as exc:
                    raise HTTPException(status_code=502, detail=str(exc)) from exc

                if not matches:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Arrived part photo did not match expected part: {vision_note}",
                    )
                settings.uploads_dir.mkdir(parents=True, exist_ok=True)
                fname = f"{ticket_id}-verified-part.jpg"
                (settings.uploads_dir / fname).write_bytes(photo_bytes)
                verified_photo_url = f"/api/uploads/{fname}"
                verified_by_photo = True
                note = note or vision_note
    else:
        body = await request.json()
        parsed = PartVerifyRequest.model_validate(body)
        part_number = parsed.part_number
        note = parsed.note
        verified_by_photo = parsed.verified_by_photo

    try:
        return store.verify_part(
            ticket_id,
            part_number=part_number,
            note=note,
            verified_by_photo=verified_by_photo,
            verified_photo_url=verified_photo_url,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/run", response_model=Ticket)
async def run_ticket_repair(
    ticket_id: str,
    runner: RuaRunner = Depends(get_rua_runner),
) -> Ticket:
    try:
        return await runner.start_ticket_run(ticket_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuaUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/tickets/{ticket_id}/stop")
async def stop_ticket_repair(
    ticket_id: str,
    runner: RuaRunner = Depends(get_rua_runner),
) -> dict:
    result = await runner.stop_arm()
    return {"ticket_id": ticket_id, **result}


@app.get("/api/tickets/{ticket_id}/trace")
def get_ticket_trace(
    ticket_id: str,
    settings: Settings = Depends(get_settings),
) -> dict:
    trace_file = Path(settings.traces_dir) / f"{ticket_id}.json"
    if not trace_file.is_file():
        raise HTTPException(status_code=404, detail=f"Trace for ticket '{ticket_id}' not found.")
    return json.loads(trace_file.read_text(encoding="utf-8"))



@app.get("/api/tickets/{ticket_id}/replay")
def get_ticket_replay(
    ticket_id: str,
    settings: Settings = Depends(get_settings),
) -> dict:
    replay_file = Path(settings.traces_dir) / ticket_id / "replay.json"
    if not replay_file.is_file():
        raise HTTPException(status_code=404, detail=f"Replay for ticket '{ticket_id}' not found.")
    return json.loads(replay_file.read_text(encoding="utf-8"))


@app.get("/api/tickets/{ticket_id}/replay/frames/{filename}")
def get_ticket_replay_frame(
    ticket_id: str,
    filename: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    safe_name = Path(filename).name
    target = Path(settings.traces_dir) / ticket_id / "frames" / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"Replay frame '{safe_name}' not found.")
    return FileResponse(target, media_type="image/jpeg")

@app.get("/api/rua/status", response_model=RuaTelemetry)
async def rua_status(runner: RuaRunner = Depends(get_rua_runner)) -> RuaTelemetry:
    return await runner.get_telemetry()


@app.get("/api/rua/camera/{camera_name}")
async def rua_camera_snapshot(
    camera_name: str,
    runner: RuaRunner = Depends(get_rua_runner),
) -> Response:
    try:
        jpeg_bytes = await runner.camera_snapshot(camera_name)
    except RuaUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@app.post("/api/rua/stop")
async def rua_stop(runner: RuaRunner = Depends(get_rua_runner)) -> dict:
    return await runner.stop_arm()


@app.post("/api/rua/reset")
async def rua_reset(runner: RuaRunner = Depends(get_rua_runner)) -> dict:
    try:
        return await runner.reset_scene()
    except RuaUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
