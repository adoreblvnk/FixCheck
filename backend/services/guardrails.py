from __future__ import annotations

import re

from backend.schemas import SafetyStatus

MIN_CONFIDENCE_THRESHOLD = 0.55

_UNKNOWN_TOKENS = {
    "",
    "unknown",
    "unclear",
    "unidentified",
    "none",
    "n/a",
    "not sure",
    "cannot determine",
}

_HAZARD_RULES: list[tuple[re.Pattern[str], list[str]]] = [
    (
        re.compile(
            r"\b(swollen|swelling|bulg(?:ing|ed)|puff(?:y|ed)|bloat(?:ed|ing)|pillow(?:ing|ed)|expanded)\b.*\b(battery|cell|pack|li-?ion|lipo)\b"
            r"|\b(battery|cell|pack|li-?ion|lipo)\b.*\b(swollen|swelling|bulg(?:ing|ed)|puff(?:y|ed)|bloat(?:ed|ing)|pillow(?:ing|ed)|expanded)\b"
            r"|\bspicy\s+pillow\b",
            re.IGNORECASE,
        ),
        ["SWOLLEN_LI_ION_BATTERY", "THERMAL_RUNAWAY_RISK", "ROBOT_EXTRACTION_REQUIRED"],
    ),
    (
        re.compile(r"\b(punctur(?:e|ed)|vent(?:ing|ed)|hiss(?:ing)?|smoke|smoking|fire|burn(?:ing|t)|thermal\s+runaway|overheat(?:ing|ed)\s+battery)\b", re.IGNORECASE),
        ["THERMAL_RUNAWAY_RISK", "ROBOT_EXTRACTION_REQUIRED"],
    ),
    (
        re.compile(r"\b(scorch(?:ed)?\s+mains|high\s+voltage|mains\s+capacitor|exposed\s+ac|power\s+supply\s+arc|live\s+mains)\b", re.IGNORECASE),
        ["HIGH_VOLTAGE_HAZARD", "ROBOT_EXTRACTION_REQUIRED"],
    ),
]


def _is_unknown(value: str) -> bool:
    normalized = value.strip().lower()
    return normalized in _UNKNOWN_TOKENS or len(normalized) < 3


def evaluate_safety(
    *,
    transcript: str,
    device_name: str,
    device_model: str,
    fault_summary: str,
    confidence: float,
    needs_more_info: bool,
    retake_prompt: str | None,
    hazard_indicators: list[str],
) -> tuple[SafetyStatus, list[str], bool, str | None]:
    """Deterministic fail-closed safety evaluation."""
    combined = " ".join(
        [
            transcript or "",
            device_name or "",
            device_model or "",
            fault_summary or "",
            " ".join(hazard_indicators or []),
        ]
    )

    flags: list[str] = []
    for pattern, rule_flags in _HAZARD_RULES:
        if pattern.search(combined):
            for flag in rule_flags:
                if flag not in flags:
                    flags.append(flag)

    if flags:
        return SafetyStatus.HAZARD, flags, False, None

    unclear_device = _is_unknown(device_name) and _is_unknown(device_model)
    unclear_fault = _is_unknown(fault_summary)

    if needs_more_info or confidence < MIN_CONFIDENCE_THRESHOLD or unclear_device or unclear_fault:
        prompt = (retake_prompt or "").strip() or (
            "Retake a well-lit photo showing the full device chassis and damaged area, "
            "and state the exact model and symptom."
        )
        return SafetyStatus.NEEDS_MORE_INFO, ["INSUFFICIENT_DIAGNOSTIC_EVIDENCE"], True, prompt

    return SafetyStatus.SAFE_REPAIR, [], False, None
