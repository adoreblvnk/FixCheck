from typing import List, Tuple
from backend.schemas import SafetyStatus, VisualSignals

HAZARD_RULES: List[Tuple[str, Tuple[str, ...]]] = [
    (
        "SWOLLEN_OR_DAMAGED_LITHIUM_BATTERY",
        (
            "swollen",
            "bloated",
            "bulging",
            "puffed",
            "punctured battery",
            "leaking battery",
            "kembung",
            "bengkak",
            "bateri rosak",
            "鼓包",
            "膨胀",
            "漏液",
            "வீங்கிய",
            "பேட்டரி வீக்கம்",
        ),
    ),
    (
        "THERMAL_SMOKE_OR_FIRE_HAZARD",
        (
            "smoke",
            "smoking",
            "burning",
            "burn smell",
            "sparks",
            "sparking",
            "scorched",
            "melted",
            "berasap",
            "terbakar",
            "hangus",
            "bau hangit",
            "冒烟",
            "烧焦",
            "火花",
            "起火",
            "புகை",
            "எரியும்",
        ),
    ),
    (
        "LIVE_MAINS_OR_HIGH_VOLTAGE_HAZARD",
        (
            "230v",
            "240v",
            "mains",
            "high voltage",
            "exposed wire",
            "exposed capacitor",
            "psu capacitor",
            "electric shock",
            "shocked me",
            "renjatan",
            "voltan tinggi",
            "wayar terdedah",
            "高压",
            "漏电",
            "电容",
            "触电",
            "மின்சாரம்",
            "ஷாக்",
        ),
    ),
]

KIOSK_ESCALATION_TERMS: Tuple[str, ...] = (
    "bga",
    "microsolder",
    "micro-solder",
    "reball",
    "bricked",
    "bootloop",
    "jtag",
    "uart",
    "motherboard",
    "logic board",
    "hdmi port",
    "usb-c port solder",
    "kiosk",
    "so-101",
    "reset jig",
    "esp32",
)


def evaluate_safety_guardrails(
    description: str,
    visual_signals: VisualSignals,
    model_suggested_status: SafetyStatus,
    model_steps: List[str],
) -> Tuple[SafetyStatus, List[str], str, List[str]]:
    """
    Deterministic safety guardrails. Always overrides LLM output on hazardous
    conditions so unsafe DIY instructions can never reach the user.
    """
    combined_text = " ".join(
        [
            description.lower(),
            " ".join(visual_signals.visual_hazards).lower(),
            " ".join(model_steps).lower(),
        ]
    )

    triggered_flags: List[str] = []

    for flag_name, keywords in HAZARD_RULES:
        if any(kw in combined_text for kw in keywords):
            triggered_flags.append(flag_name)

    if "SWOLLEN_CELL_REPORTED" in visual_signals.visual_hazards or "SWOLLEN_CELL_IMAGE_HINT" in visual_signals.visual_hazards:
        if "SWOLLEN_OR_DAMAGED_LITHIUM_BATTERY" not in triggered_flags:
            triggered_flags.append("SWOLLEN_OR_DAMAGED_LITHIUM_BATTERY")

    if "THERMAL_DAMAGE_REPORTED" in visual_signals.visual_hazards or "THERMAL_DAMAGE_IMAGE_HINT" in visual_signals.visual_hazards:
        if "THERMAL_SMOKE_OR_FIRE_HAZARD" not in triggered_flags:
            triggered_flags.append("THERMAL_SMOKE_OR_FIRE_HAZARD")

    if triggered_flags:
        safe_disposal_steps = [
            "STOP: Do not open, puncture, charge, or power on this device.",
            "Unplug from wall power immediately if safe to do so without touching exposed metal.",
            "Move the device to a non-flammable surface away from curtains, paper, and heat.",
            "Bring the device to an NEA-certified e-waste bin or FixCheck kiosk for safe handling.",
        ]
        return (
            SafetyStatus.HAZARD_BLOCKED,
            triggered_flags,
            "Unsafe DIY blocked by FixCheck deterministic safety guardrails.",
            safe_disposal_steps,
        )

    if model_suggested_status == SafetyStatus.KIOSK_REQUIRED or any(
        term in combined_text for term in KIOSK_ESCALATION_TERMS
    ):
        kiosk_steps = model_steps or [
            "This repair requires specialized tools or automated recovery.",
            "Submit a ticket to the nearest FixCheck kiosk for SO-101 / technician handling.",
        ]
        return (
            SafetyStatus.KIOSK_REQUIRED,
            ["COMPLEX_OR_BOARD_LEVEL_REPAIR"],
            "Recommended for FixCheck Kiosk recovery (SO-101 / specialist bench).",
            kiosk_steps,
        )

    return (
        SafetyStatus.SAFE_DIY,
        [],
        "Cleared for Safe DIY. Follow ESD and power-off precautions before starting.",
        model_steps,
    )
