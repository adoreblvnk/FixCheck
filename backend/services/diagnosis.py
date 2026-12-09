from __future__ import annotations

import base64
import io
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
import httpx
from PIL import Image, ImageOps

from backend.config import Settings


class DiagnosisError(RuntimeError):
    """Raised when Adaption Labs vision/fault diagnosis fails."""


@dataclass
class DiagnosisResult:
    device_name: str
    device_model: str
    fault_summary: str
    fault_category: str
    confidence: float
    needs_more_info: bool
    retake_prompt: str | None
    hazard_indicators: list[str] = field(default_factory=list)
    recommended_part_name: str = ""
    recommended_part_number: str = ""
    estimated_device_replacement_sgd: float = 1500.0
    repair_steps: list[str] = field(default_factory=list)
    reasoning: list[str] = field(default_factory=list)
    model_used: str = ""

_DIAGNOSIS_SYSTEM_PROMPT = """You are FixCheck's electronics repair intake diagnostic engine for small repair shops.
Analyze all provided photos and the technician's voice/text note, then return ONLY a single valid JSON object with these exact keys:
{
  "device_name": string (e.g. "Framework Laptop 13"),
  "device_model": string (e.g. "13th Gen / 55Wh or 61Wh Battery" or specific model visible/mentioned),
  "fault_summary": string (concise, direct fault description),
  "fault_category": string (one of: "battery_swollen", "battery_degraded", "display", "keyboard_trackpad", "port_power", "storage_memory", "cooling", "board_level", "unknown"),
  "confidence": number between 0.0 and 1.0,
  "needs_more_info": boolean (true if photos/note are blurry, dark, ambiguous, or missing key evidence),
  "retake_prompt": string or null (specific instruction for what photo/detail to capture if needs_more_info is true),
  "hazard_indicators": array of short strings (e.g. ["swollen battery", "thermal risk"] if any battery swelling, bulging, puncture, smoke, or high-voltage hazard is visible or reported; otherwise []),
  "recommended_part_name": string (exact replacement part name, e.g. "Framework Laptop 13 Battery 55Wh"),
  "recommended_part_number": string (known OEM part number/SKU if applicable, e.g. "FRANBBAT01" or ""),
  "estimated_device_replacement_sgd": number (realistic SGD price to buy a replacement device in Singapore),
  "repair_steps": array of 3-6 concise imperative steps to replace the part,
  "reasoning": array of 3-5 concise observations explaining what is visible in the photos/note and why you reached this diagnosis and part selection
}
Rules:
- Never invent a fault if evidence is unclear; set needs_more_info=true and confidence < 0.5.
- If a lithium-ion battery shows any swelling, puffing, bulging, or lifting the trackpad/chassis, include "swollen battery" in hazard_indicators and set fault_category="battery_swollen".
- Return strictly JSON with no extra prose."""


def _encode_image_jpeg_data_url(image_bytes: bytes, max_dim: int = 1280) -> str:
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((max_dim, max_dim))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception as exc:
        raise DiagnosisError(f"Invalid image upload: {exc}") from exc


def _extract_json_object(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise DiagnosisError(f"Adaption model returned non-JSON response: {raw_text[:240]}") from exc
    if not isinstance(parsed, dict):
        raise DiagnosisError("Adaption model JSON payload is not an object.")
    return parsed


async def diagnose_intake(
    *,
    photos: list[bytes],
    transcript: str,
    settings: Settings,
    on_log: Callable[[str], Awaitable[None]] | None = None,
) -> DiagnosisResult:
    if not settings.adaption_api_key.strip():
        raise DiagnosisError("ADAPTION_API_KEY is not configured.")
    if not photos and not transcript.strip():
        raise DiagnosisError("At least one photo or voice/text note is required.")

    content_parts: list[dict] = [
        {
            "type": "text",
            "text": (
                f"Technician note / transcript:\n{transcript.strip() or '(no note provided)'}\n\n"
                f"Attached photos: {len(photos)}. Diagnose the device and fault in strict JSON."
            ),
        }
    ]
    for photo_bytes in photos:
        content_parts.append(
            {
                "type": "image_url",
                "image_url": {"url": _encode_image_jpeg_data_url(photo_bytes)},
            }
        )

    url = f"{settings.adaption_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.adaption_model,
        "messages": [
            {"role": "system", "content": _DIAGNOSIS_SYSTEM_PROMPT},
            {"role": "user", "content": content_parts},
        ],
        "temperature": 0.1,
    }

    message_content = ""
    model_used = settings.adaption_model
    streamed_reasoning = ""

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            if on_log is not None:
                stream_payload = {**payload, "stream": True}
                async with client.stream(
                    "POST",
                    url,
                    headers={
                        "Authorization": f"Bearer {settings.adaption_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=stream_payload,
                ) as resp:
                    if resp.status_code >= 400:
                        err_body = (await resp.aread()).decode("utf-8", errors="replace")
                        raise DiagnosisError(
                            f"Adaption Labs returned HTTP {resp.status_code}: {err_body[:300]}"
                        )
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if "text/event-stream" in ctype:
                        reasoning_buf = ""
                        async for line in resp.aiter_lines():
                            if not line.startswith("data:"):
                                continue
                            raw_chunk = line[5:].strip()
                            if not raw_chunk or raw_chunk == "[DONE]":
                                continue
                            try:
                                chunk = json.loads(raw_chunk)
                            except json.JSONDecodeError:
                                continue
                            if chunk.get("model"):
                                model_used = str(chunk["model"])
                            choices = chunk.get("choices") or []
                            if not choices:
                                continue
                            delta = choices[0].get("delta") or {}
                            rc = delta.get("reasoning_content") or delta.get("reasoning") or ""
                            if rc:
                                streamed_reasoning += rc
                                reasoning_buf += rc
                                while "\n" in reasoning_buf or len(reasoning_buf) >= 110:
                                    if "\n" in reasoning_buf:
                                        part, reasoning_buf = reasoning_buf.split("\n", 1)
                                    else:
                                        split_at = reasoning_buf.rfind(" ", 0, 110)
                                        if split_at <= 0:
                                            split_at = 110
                                        part, reasoning_buf = reasoning_buf[:split_at], reasoning_buf[split_at:]
                                    cleaned_part = part.strip()
                                    if cleaned_part:
                                        await on_log(cleaned_part)
                            if delta.get("content"):
                                message_content += str(delta["content"])
                        if reasoning_buf.strip():
                            await on_log(reasoning_buf.strip())
                    else:
                        body = json.loads((await resp.aread()).decode("utf-8"))
                        model_used = str(body.get("model") or model_used)
                        msg = body["choices"][0]["message"]
                        message_content = str(msg.get("content") or "")
                        rc = str(msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
                        if rc:
                            streamed_reasoning = rc
                            for rl in rc.splitlines():
                                if rl.strip():
                                    await on_log(rl.strip())
            else:
                resp = await client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {settings.adaption_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
                if resp.status_code >= 400:
                    raise DiagnosisError(
                        f"Adaption Labs returned HTTP {resp.status_code}: {resp.text[:300]}"
                    )
                body = resp.json()
                model_used = str(body.get("model") or model_used)
                message_content = body["choices"][0]["message"]["content"]
    except DiagnosisError:
        raise
    except Exception as exc:
        raise DiagnosisError(f"Adaption Labs request failed: {exc}") from exc

    if not message_content.strip():
        raise DiagnosisError("Adaption Labs returned an empty diagnosis response.")

    data = _extract_json_object(message_content)
    def _as_float(val: object, default: float) -> float:
        try:
            return float(val)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return default

    confidence = max(0.0, min(1.0, _as_float(data.get("confidence"), 0.0)))
    replacement_sgd = max(50.0, _as_float(data.get("estimated_device_replacement_sgd"), 1500.0))
    hazards = data.get("hazard_indicators") or []
    if isinstance(hazards, str):
        hazards = [hazards]
    steps = data.get("repair_steps") or []
    if isinstance(steps, str):
        steps = [steps]
    reasoning_raw = data.get("reasoning") or []
    if isinstance(reasoning_raw, str):
        reasoning_raw = [reasoning_raw]
    reasoning = [str(r).strip() for r in reasoning_raw if str(r).strip()]

    if on_log is not None and not streamed_reasoning and reasoning:
        for step_reason in reasoning:
            await on_log(step_reason)

    return DiagnosisResult(
        device_name=str(data.get("device_name") or "Unknown Device").strip(),
        device_model=str(data.get("device_model") or "").strip(),
        fault_summary=str(data.get("fault_summary") or "Unclear fault").strip(),
        fault_category=str(data.get("fault_category") or "unknown").strip(),
        confidence=confidence,
        needs_more_info=bool(data.get("needs_more_info", False)),
        retake_prompt=(str(data["retake_prompt"]).strip() if data.get("retake_prompt") else None),
        hazard_indicators=[str(h).strip() for h in hazards if str(h).strip()],
        recommended_part_name=str(data.get("recommended_part_name") or "").strip(),
        recommended_part_number=str(data.get("recommended_part_number") or "").strip(),
        estimated_device_replacement_sgd=replacement_sgd,
        repair_steps=[str(s).strip() for s in steps if str(s).strip()],
        reasoning=reasoning,
        model_used=model_used,
    )


async def verify_part_photo(
    *,
    photo_bytes: bytes,
    expected_part_name: str,
    expected_part_number: str,
    settings: Settings,
) -> tuple[bool, str]:
    """Verify an arrived replacement part photo against expected part details using Adaption vision."""
    if not settings.adaption_api_key.strip():
        raise DiagnosisError("ADAPTION_API_KEY is not configured.")

    url = f"{settings.adaption_base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.adaption_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You verify whether a photographed replacement electronics part matches the expected part. "
                    'Return strictly JSON: {"matches": boolean, "detected_part_number": string, "note": string}.'
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"Expected part: {expected_part_name or 'replacement part'}\n"
                            f"Expected part number: {expected_part_number or '(not specified)'}\n"
                            "Does this photo show the matching replacement part in intact condition?"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image_jpeg_data_url(photo_bytes)},
                    },
                ],
            },
        ],
        "temperature": 0.1,
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.adaption_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except Exception as exc:
        raise DiagnosisError(f"Adaption part verification failed: {exc}") from exc

    if resp.status_code >= 400:
        raise DiagnosisError(f"Adaption Labs returned HTTP {resp.status_code}: {resp.text[:300]}")

    content = resp.json()["choices"][0]["message"]["content"]
    parsed = _extract_json_object(content)
    matches = bool(parsed.get("matches", False))
    note = str(parsed.get("note") or parsed.get("detected_part_number") or "").strip()
    return matches, note
