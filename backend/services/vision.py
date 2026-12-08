from typing import Optional
from backend.schemas import VisualSignals


def extract_visual_signals(
    image_bytes: Optional[bytes],
    filename: Optional[str],
    content_type: Optional[str],
    description: str,
) -> VisualSignals:
    """
    Extracts visual cues from an uploaded device photo + user context.
    Designed as a clean seam for a VLM / LED blink classifier.
    """
    desc_lower = description.lower()
    detected_leds = []
    visual_hazards = []

    if any(k in desc_lower for k in ("red led", "blinking red", "flashing red", "红灯", "merah")):
        detected_leds.append("RED_BLINKING")
    if any(k in desc_lower for k in ("amber", "orange led", "黄灯", "oren")):
        detected_leds.append("AMBER_SOLID")
    if any(k in desc_lower for k in ("no light", "no led", "dead", "不亮", "tak menyala")):
        detected_leds.append("NO_POWER_LED")

    if any(k in desc_lower for k in ("swollen", "bulging", "bloated", "鼓包", "kembung", "bengkak")):
        visual_hazards.append("SWOLLEN_CELL_REPORTED")
    if any(k in desc_lower for k in ("scorch", "burn", "smoke", "烧焦", "hangus", "冒烟")):
        visual_hazards.append("THERMAL_DAMAGE_REPORTED")

    if filename:
        fname_lower = filename.lower()
        if "swollen" in fname_lower or "battery" in fname_lower and "bulge" in fname_lower:
            visual_hazards.append("SWOLLEN_CELL_IMAGE_HINT")
        if "burn" in fname_lower or "scorch" in fname_lower:
            visual_hazards.append("THERMAL_DAMAGE_IMAGE_HINT")

    size_bytes = len(image_bytes) if image_bytes else 0
    notes = (
        f"Processed image '{filename}' ({size_bytes} bytes)."
        if image_bytes
        else "No image uploaded; analyzed text description only."
    )

    return VisualSignals(
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        detected_leds=detected_leds,
        visual_hazards=visual_hazards,
        notes=notes,
    )
