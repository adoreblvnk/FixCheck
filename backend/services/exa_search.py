from __future__ import annotations
from collections.abc import Callable

import asyncio
import re
from urllib.parse import urlparse

from exa_py import Exa

from backend.config import Settings
from backend.schemas import CostComparison, ManualReference, PartListing


class ExaSearchError(RuntimeError):
    """Raised when live Exa search fails."""


_CURRENCY_TO_SGD = {
    "SGD": 1.0,
    "S$": 1.0,
    "USD": 1.34,
    "US$": 1.34,
    "$": 1.34,
    "MYR": 0.30,
    "RM": 0.30,
    "CNY": 0.19,
    "RMB": 0.19,
    "¥": 0.19,
    "EUR": 1.45,
    "€": 1.45,
    "GBP": 1.70,
    "£": 1.70,
}

_PRICE_PATTERN = re.compile(
    r"(S\$|SGD|US\$|USD|RM|MYR|RMB|CNY|¥|€|£|\$)\s?(\d{1,4}(?:,\d{3})*(?:\.\d{1,2})?)",
    re.IGNORECASE,
)


def _vendor_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if "carousell" in host:
        return "Carousell"
    if "taobao" in host or "tmall" in host:
        return "Taobao"
    if "frame.work" in host:
        return "Framework Marketplace"
    if "shopee" in host:
        return "Shopee"
    if "lazada" in host:
        return "Lazada"
    if "aliexpress" in host:
        return "AliExpress"
    if "amazon" in host:
        return "Amazon"
    if "ifixit" in host:
        return "iFixit"
    return host or "Online Store"


def _extract_price(text: str, url: str) -> tuple[float | None, str]:
    match = _PRICE_PATTERN.search(text or "")
    if not match:
        return None, ""
    raw_symbol = match.group(1).upper()
    raw_amount = match.group(2).replace(",", "")
    try:
        amount = float(raw_amount)
    except ValueError:
        return None, ""
    if amount <= 0 or amount > 5000:
        return None, ""

    # On Singapore domains, bare "$" is SGD
    if raw_symbol == "$" and (".sg" in url.lower() or "carousell" in url.lower()):
        rate = 1.0
        label = f"S${amount:,.2f}"
    else:
        rate = _CURRENCY_TO_SGD.get(raw_symbol, 1.0)
        label = f"{match.group(1)}{match.group(2)}"

    sgd = round(amount * rate, 2)
    return sgd, label


def _clean_snippet(text: str, max_len: int = 240) -> str:
    compact = re.sub(r"\s+", " ", (text or "")).strip()
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 1].rstrip() + "…"


def _extract_steps_from_text(text: str) -> list[str]:
    steps: list[str] = []
    for line in (text or "").splitlines():
        m = re.match(r"^\s*(?:Step\s+)?(\d{1,2})[.):\-]\s+(.{12,180})$", line.strip(), re.IGNORECASE)
        if m:
            step = re.sub(r"\s+", " ", m.group(2)).strip()
            if step and step not in steps:
                steps.append(step)
        if len(steps) >= 6:
            break
    return steps


def _search_manual_sync(
    *,
    device_name: str,
    device_model: str,
    fault_summary: str,
    diagnosis_steps: list[str],
    settings: Settings,
    on_log: Callable[[str], None] | None = None,
) -> ManualReference | None:
    if not settings.exa_api_key.strip():
        raise ExaSearchError("EXA_API_KEY is not configured.")

    query = f"{device_name} {device_model} {fault_summary} replacement repair guide manual iFixit".strip()
    if on_log:
        on_log(f'[Exa] Query: "{query}"')
    try:
        exa = Exa(api_key=settings.exa_api_key)
        res = exa.search(
            query,
            num_results=3,
            contents={"text": {"max_characters": 1200}},
        )
    except Exception as exc:
        raise ExaSearchError(f"Exa service manual search failed: {exc}") from exc

    if not res.results:
        if on_log:
            on_log("[Exa] 0 matching repair guides")
        return None
    if on_log:
        domains = ", ".join(_vendor_from_url(r.url or "") for r in res.results[:3])
        on_log(f"[Exa] Found {len(res.results)} guides ({domains})")
    ranked = sorted(
        res.results,
        key=lambda r: (
            0
            if any(k in (r.url or "").lower() for k in ("ifixit.com", "guides.frame.work", "frame.work"))
            else 1
        ),
    )
    top = ranked[0]
    if on_log:
        on_log(f"[Exa] Selected {(top.title or device_name).strip()} ({top.url})")
    text = top.text or ""
    extracted_steps = _extract_steps_from_text(text)
    steps = extracted_steps if len(extracted_steps) >= 3 else diagnosis_steps[:6]

    return ManualReference(
        title=(top.title or f"{device_name} Repair Guide").strip(),
        url=top.url,
        snippet=_clean_snippet(text, 260),
        steps=steps,
    )


def _search_parts_sync(
    *,
    device_name: str,
    device_model: str,
    part_name: str,
    part_number: str,
    settings: Settings,
    on_log: Callable[[str], None] | None = None,
) -> list[PartListing]:
    if not settings.exa_api_key.strip():
        raise ExaSearchError("EXA_API_KEY is not configured.")

    part_query = part_name or f"{device_name} {device_model} replacement part"
    sku_suffix = f" {part_number}" if part_number else ""
    brand_token = (device_name.split()[0].lower() if device_name.strip() else "")
    sku_token = part_number.strip().lower()

    excluded_domains = (
        "community.frame.work",
        "reddit.com",
        "youtube.com",
        "youtu.be",
        "quora.com",
        "ifixit.com",
        "wikipedia.org",
    )
    competing_brands = ("dell", "xps", "lenovo", "thinkpad", "macbook", "asus", "acer", "pavilion", "elitebook", "razer")
    noise_terms = ("m2.5", "screw", "screwdriver", "sticker", "decal", "sleeve", "getting more expensive", "motherboard", "dram", "通义", "新闻")
    queries = [
        (f'"{device_name}" {part_query}{sku_suffix} buy price', ["carousell.sg", "taobao.com", "shopee.sg", "lazada.sg"]),
        (f'"{device_name}" {part_query}{sku_suffix} replacement battery buy price', None),
    ]

    exa = Exa(api_key=settings.exa_api_key)
    seen_urls: set[str] = set()
    listings: list[PartListing] = []
    errors: list[str] = []

    for q, domains in queries:
        if on_log:
            scope = ", ".join(domains) if domains else "open web"
            on_log(f'[Exa] Query: "{q}" [{scope}]')
        try:
            kwargs: dict = {
                "num_results": 6,
                "contents": {"text": {"max_characters": 600}},
            }
            if domains:
                kwargs["include_domains"] = domains
            res = exa.search(q, **kwargs)
        except Exception as exc:
            errors.append(str(exc))
            if on_log:
                on_log(f"[Exa] Error: {exc}")
            continue
        if on_log:
            on_log(f"[Exa] Scanned {len(res.results)} candidates")
        for item in res.results:
            url = (item.url or "").strip()
            if not url or url in seen_urls:
                continue
            lower_url = url.lower()
            if any(bad in lower_url for bad in excluded_domains):
                continue
            title = (item.title or part_query).strip()
            text = item.text or ""
            haystack = f"{title} {text}".lower()
            if any(b in haystack for b in competing_brands if b != brand_token):
                continue
            if any(n in title.lower() for n in noise_terms):
                continue
            if brand_token and brand_token not in haystack and (not sku_token or sku_token not in haystack):
                continue

            seen_urls.add(url)
            price_sgd, price_text = _extract_price(f"{title} {text}", url)
            vendor = _vendor_from_url(url)
            if on_log:
                price_lbl = f"S${price_sgd:.0f}" if price_sgd is not None else (price_text or "listing")
                on_log(f"[Exa] Matched {vendor} · {price_lbl} · {title[:68]}")
            listings.append(
                PartListing(
                    title=title,
                    vendor=vendor,
                    url=url,
                    price_sgd=price_sgd,
                    price_text=price_text,
                    snippet=_clean_snippet(text, 180),
                )
            )

    if not listings and errors:
        raise ExaSearchError(f"Exa part search failed: {'; '.join(errors)}")

    # Sort listings with real extracted prices first, then by vendor relevance
    listings.sort(key=lambda item: (0 if item.price_sgd is not None else 1, item.price_sgd or 99999.0))
    if on_log:
        on_log(f"[Exa] {min(len(listings), 6)} verified replacement listings")
    return listings[:6]


async def search_service_manual(
    *,
    device_name: str,
    device_model: str,
    fault_summary: str,
    diagnosis_steps: list[str],
    settings: Settings,
    on_log: Callable[[str], None] | None = None,
) -> ManualReference | None:
    return await asyncio.to_thread(
        _search_manual_sync,
        device_name=device_name,
        device_model=device_model,
        fault_summary=fault_summary,
        diagnosis_steps=diagnosis_steps,
        settings=settings,
        on_log=on_log,
    )


async def search_part_listings(
    *,
    device_name: str,
    device_model: str,
    part_name: str,
    part_number: str,
    settings: Settings,
    on_log: Callable[[str], None] | None = None,
) -> list[PartListing]:
    return await asyncio.to_thread(
        _search_parts_sync,
        device_name=device_name,
        device_model=device_model,
        part_name=part_name,
        part_number=part_number,
        settings=settings,
        on_log=on_log,
    )


def build_cost_comparison(
    part_listings: list[PartListing],
    replacement_device_sgd: float,
) -> CostComparison:
    priced = [item.price_sgd for item in part_listings if item.price_sgd is not None and item.price_sgd > 0]
    if priced:
        part_cost = round(min(priced), 2)
        savings = round(max(0.0, replacement_device_sgd - part_cost), 2)
        pct = round((savings / replacement_device_sgd) * 100) if replacement_device_sgd > 0 else 0
        summary = f"Repair saves ~S${savings:,.0f} ({pct}%) versus replacing the device (~S${replacement_device_sgd:,.0f})."
        return CostComparison(
            part_cost_sgd=part_cost,
            replacement_device_sgd=round(replacement_device_sgd, 2),
            savings_sgd=savings,
            summary=summary,
        )

    return CostComparison(
        part_cost_sgd=None,
        replacement_device_sgd=round(replacement_device_sgd, 2),
        savings_sgd=None,
        summary=f"Check vendor listings for live part pricing against ~S${replacement_device_sgd:,.0f} device replacement.",
    )
