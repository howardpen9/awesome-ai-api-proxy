"""Mistral AI (official first-party API) — public model catalogue, no auth.

https://docs.mistral.ai/models is a Next.js page whose server-rendered
payload (`self.__next_f.push([1, "..."])` script chunks) embeds every model
card as JSON, including `modelIds`, `status` and a `pricing` list of
`{direction, priceUsd, unit}`. The same per-model figures back the API price
table on https://mistral.ai/pricing (which renders them client-side).

We emit only token-priced lines (`/M Tokens`): input, cached input, output.
Per-minute audio, per-character TTS and per-1000-page OCR prices have no
matching `Unit` yet and are skipped (still counted in `raw_model_count`).
Retired models (status `retired`, or a `retiredAt` date already past at
capture time) and zero-priced (free) lines are skipped. Third-party models
Mistral serves on its own API (cards tagged `third-party`, e.g. GLM,
DeepSeek) are kept, flagged in `notes`.

This is the vendor's own list price — the upstream that relays forward to —
so `channel_type="official"`.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from ._common import FetchResult, PriceRecord, http_client

PROVIDER_ID = "mistral"
PROVIDER_NAME = "Mistral AI"
SOURCE_URL = "https://docs.mistral.ai/models"

_CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', re.S)
_LINE_RE = re.compile(r"^[0-9a-f]+:(\[.*)$")

_DIRECTION_TO_UNIT = {
    "input": "per_1m_input_tokens",
    "inputCached": "per_1m_input_cache_read_tokens",
    "output": "per_1m_output_tokens",
}
_SKIP_STATUSES = {"retired"}


def _decode_flight_payload(html: str) -> str:
    """Join the React flight chunks embedded in the HTML into one text blob."""
    chunks = _CHUNK_RE.findall(html)
    return "".join(json.loads(f'"{c}"') for c in chunks)


def _collect_model_cards(payload: str) -> dict[str, dict]:
    """Every dict carrying both `modelIds` and `pricing`, keyed by slug."""
    cards: dict[str, dict] = {}

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if "modelIds" in node and "pricing" in node and node.get("slug"):
                cards.setdefault(node["slug"], node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for line in payload.split("\n"):
        m = _LINE_RE.match(line)
        if not m:
            continue
        try:
            walk(json.loads(m.group(1)))
        except json.JSONDecodeError:
            continue
    return cards


def parse(html: str, *, today: str | None = None) -> tuple[list[PriceRecord], int]:
    """Parse the docs page HTML. Split out from fetch() so tests can feed fixtures.

    `today` (YYYY-MM-DD, default: UTC now) decides which `retiredAt` dates are past.
    """
    today = today or datetime.now(timezone.utc).date().isoformat()
    cards = _collect_model_cards(_decode_flight_payload(html))
    if not cards:
        raise ValueError(f"no model cards found in {SOURCE_URL}; page layout may have changed")

    records: list[PriceRecord] = []
    for card in cards.values():
        status = card.get("status") or "unknown"
        model_ids = card.get("modelIds") or []
        if status in _SKIP_STATUSES or not model_ids:
            continue
        retired_at = (card.get("retiredAt") or "")[:10]
        if retired_at and retired_at <= today:
            continue
        note_parts = [f"status={status}"]
        if "third-party" in (card.get("tags") or []):
            note_parts.append("third-party model served on the Mistral API")
        if retired_at:
            note_parts.append(f"retires {retired_at}")
        if len(model_ids) > 1:
            note_parts.append("aliases: " + ", ".join(model_ids[1:]))
        notes = "; ".join(note_parts)

        for line in card.get("pricing") or []:
            if (line.get("unit") or "").strip().lower() != "/m tokens":
                continue
            unit = _DIRECTION_TO_UNIT.get(line.get("direction") or "")
            if unit is None:
                continue
            try:
                price = float(line.get("priceUsd"))
            except (TypeError, ValueError):
                continue
            if price <= 0:
                continue
            records.append(
                PriceRecord(
                    provider_id=PROVIDER_ID,
                    provider_name=PROVIDER_NAME,
                    raw_model_name=model_ids[0],
                    channel_type="official",
                    unit=unit,  # type: ignore[arg-type]
                    price_usd=price,
                    source_url=SOURCE_URL,
                    method="dom",
                    notes=notes,
                )
            )
    return records, len(cards)


def fetch() -> FetchResult:
    with http_client() as c:
        r = c.get(SOURCE_URL, headers={"Accept": "text/html"})
        r.raise_for_status()
        html = r.text

    records, raw_count = parse(html)
    return FetchResult(provider_id=PROVIDER_ID, records=records, raw_model_count=raw_count)
