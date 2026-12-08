import re
from typing import List
import httpx
from backend.config import Settings
from backend.schemas import BOMItem

FALLBACK_SG_PRICES = {
    "12v 1.5a dc router power adapter": (12.90, "Sim Lim Square / Challenger SG", "https://www.challenger.sg/search?q=12V+power+adapter"),
    "cat6 ethernet patch cable 1m": (6.50, "Challenger SG", "https://www.challenger.sg/search?q=cat6+cable"),
    "laptop replacement cooling fan 5v": (24.00, "Sim Lim Square Parts SG", "https://www.lazada.sg/catalog/?q=laptop+cooling+fan"),
    "thermal paste syringe 4g": (11.50, "Bizgram Sim Lim SG", "https://www.bizgram.com/"),
    "usb-c 65w gan power adapter": (34.90, "Challenger SG", "https://www.challenger.sg/search?q=65W+GaN"),
    "braided usb-c cable 1.5m": (9.90, "Challenger SG", "https://www.challenger.sg/search?q=usb-c+cable"),
}


def _extract_sgd_price(text: str, default: float = 18.00) -> float:
    match = re.search(r"(?:S\$|SGD\s*)\s*(\d+(?:\.\d{1,2})?)", text, re.IGNORECASE)
    if match:
        val = float(match.group(1))
        if 1.0 <= val <= 1000.0:
            return round(val, 2)
    return default


async def fetch_bom_pricing(settings: Settings, part_names: List[str]) -> List[BOMItem]:
    if not part_names:
        return []

    bom_items: List[BOMItem] = []

    for part in part_names:
        key = part.lower().strip()
        fallback_price, fallback_source, fallback_url = FALLBACK_SG_PRICES.get(
            key,
            (18.00, "Singapore Electronics Supplier", f"https://www.lazada.sg/catalog/?q={part.replace(' ', '+')}"),
        )

        if not settings.exa_api_key:
            bom_items.append(
                BOMItem(
                    part_name=part,
                    qty=1,
                    estimated_sgd=fallback_price,
                    source_name=fallback_source,
                    source_url=fallback_url,
                    in_stock_hint="SG reference estimate",
                )
            )
            continue

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(
                    "https://api.exa.ai/search",
                    headers={
                        "x-api-key": settings.exa_api_key,
                        "Content-Type": "application/json",
                    },
                    json={
                        "query": f"{part} price Singapore SGD",
                        "numResults": 1,
                        "contents": {"text": {"maxCharacters": 400}},
                    },
                )
                resp.raise_for_status()
                results = resp.json().get("results", [])
                if results:
                    top = results[0]
                    snippet = top.get("text", "") or top.get("title", "")
                    price = _extract_sgd_price(snippet, fallback_price)
                    bom_items.append(
                        BOMItem(
                            part_name=part,
                            qty=1,
                            estimated_sgd=price,
                            source_name=top.get("title", fallback_source)[:60],
                            source_url=top.get("url", fallback_url),
                            in_stock_hint="Exa live SG lookup",
                        )
                    )
                    continue
        except Exception:
            pass

        bom_items.append(
            BOMItem(
                part_name=part,
                qty=1,
                estimated_sgd=fallback_price,
                source_name=fallback_source,
                source_url=fallback_url,
                in_stock_hint="SG fallback estimate",
            )
        )

    return bom_items
