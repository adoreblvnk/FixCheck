import json
from typing import Any, Dict, List, Optional
import httpx
from backend.config import Settings
from backend.schemas import SafetyStatus, VisualSignals


def detect_language_hint(text: str, explicit_hint: Optional[str] = None) -> str:
    if explicit_hint:
        return explicit_hint.lower()
    if any("\u4e00" <= ch <= "\u9fff" for ch in text):
        return "zh"
    if any("\u0b80" <= ch <= "\u0bff" for ch in text):
        return "ta"
    lower = text.lower()
    if any(w in lower for w in ("lah", "lor", "leh", "sia", "spoilt", "cannot on", "kena")):
        return "singlish"
    if any(w in lower for w in ("rosak", "tak boleh", "menyala", "bateri", "kuasa")):
        return "ms"
    return "en"


def _local_fallback_diagnosis(
    description: str,
    language: str,
    visual_signals: VisualSignals,
    device_type: Optional[str],
) -> Dict[str, Any]:
    lower = description.lower()

    if "router" in lower or "wifi" in lower or "RED_BLINKING" in visual_signals.detected_leds:
        return {
            "device_summary": device_type or "Home Wi-Fi Router (WAN/Power fault)",
            "safety_status": SafetyStatus.KIOSK_REQUIRED
            if any(k in lower for k in ("bricked", "bootloop", "firmware", "jtag", "reset jig"))
            else SafetyStatus.SAFE_DIY,
            "steps": [
                "Power off the router and inspect the 12V DC power adapter barrel plug.",
                "Perform a 30-second pinhole reset while powered on.",
                "If red LED persists, replace the 12V 1.5A DC power adapter or Cat6 WAN cable.",
            ],
            "parts_needed": ["12V 1.5A DC Router Power Adapter", "Cat6 Ethernet Patch Cable 1m"],
            "model_source": "local-fallback",
        }

    if "fan" in lower or "laptop" in lower or "overheat" in lower:
        return {
            "device_summary": device_type or "Laptop Cooling Fan / Thermal Assembly",
            "safety_status": SafetyStatus.SAFE_DIY,
            "steps": [
                "Shut down the laptop completely and disconnect the charger.",
                "Remove bottom cover screws and disconnect the internal battery connector first.",
                "Clean dust from heatsink fins and swap the noisy cooling fan + thermal paste.",
            ],
            "parts_needed": ["Laptop Replacement Cooling Fan 5V", "Thermal Paste Syringe 4g"],
            "model_source": "local-fallback",
        }

    return {
        "device_summary": device_type or "Consumer Electronics Device",
        "safety_status": SafetyStatus.SAFE_DIY,
        "steps": [
            "Disconnect power and inspect external cables and connectors for loose fit.",
            "Test with a known-good USB-C / DC power adapter.",
            "Replace worn external cable or fuse if continuity fails.",
        ],
        "parts_needed": ["USB-C 65W GaN Power Adapter", "Braided USB-C Cable 1.5m"],
        "model_source": "local-fallback",
    }


async def run_diagnosis_model(
    settings: Settings,
    description: str,
    language_hint: Optional[str],
    visual_signals: VisualSignals,
    device_type: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calls Adaption-hosted gemma-3-4b-it OpenAI-compatible endpoint when configured,
    and falls back cleanly to deterministic local diagnostics if offline/unconfigured.
    """
    detected_lang = detect_language_hint(description, language_hint)

    if not settings.adaption_api_key:
        result = _local_fallback_diagnosis(description, detected_lang, visual_signals, device_type)
        result["detected_language"] = detected_lang
        return result

    system_prompt = (
        "You are FixCheck, an electronics repair triage assistant. "
        "Respond strictly in JSON with keys: device_summary (string), "
        "safety_status ('SAFE_DIY' | 'HAZARD_BLOCKED' | 'KIOSK_REQUIRED'), "
        "steps (array of concise strings), parts_needed (array of part name strings)."
    )
    user_prompt = (
        f"Language: {detected_lang}\n"
        f"Device hint: {device_type or 'unknown'}\n"
        f"Visual signals: {visual_signals.model_dump_json()}\n"
        f"User description: {description}"
    )

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{settings.adaption_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.adaption_api_key}"},
                json={
                    "model": settings.adaption_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            parsed["detected_language"] = detected_lang
            parsed["model_source"] = f"adaption:{settings.adaption_model}"
            parsed["safety_status"] = SafetyStatus(parsed.get("safety_status", "SAFE_DIY"))
            return parsed
    except Exception:
        result = _local_fallback_diagnosis(description, detected_lang, visual_signals, device_type)
        result["detected_language"] = detected_lang
        result["model_source"] = "local-fallback-after-api-error"
        return result
