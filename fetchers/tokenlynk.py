"""TokenLynk publishes final USD prices in data.models, including multiple groups.

A provider has only one cell per canonical model and unit in the tier table.
Qualify repeated model names so a random first group never becomes that cell.
Group numbers are one-based ranks of sorted enabled group names within this
snapshot. Point to the exact source row without copying operator-supplied
slogans or formatting into generated Markdown. No cache-write unit exists in
PriceRecord, so cache_create_price and cache_create_price_1h are omitted.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import UTC, datetime

from ._common import FetchResult, PriceRecord, Unit, http_client

PROVIDER_ID = "tokenlynk"
PROVIDER_NAME = "TokenLynk (飞梁API)"
SOURCE_URL = "https://tokenlynk.online/api/pricing"
_TOKEN_FIELDS: dict[str, Unit] = {
    "input_price": "per_1m_input_tokens",
    "output_price": "per_1m_output_tokens",
    "cache_input_price": "per_1m_input_cache_read_tokens",
}


def _rates(row: dict) -> list[tuple[Unit, float]]:
    unit = row.get("price_unit", "per_1m_tokens")
    if unit == "per_request":
        # The feed uses input_price for a flat request price, even on image models.
        if row.get("output_price") is not None or row.get("cache_input_price") is not None:
            raise ValueError("Unexpected fields on a per-request quote")
        fields: dict[str, Unit] = {"input_price": "per_request"}
    elif unit == "per_1m_tokens":
        fields = _TOKEN_FIELDS
    else:
        raise ValueError("Unrecognized billing unit")
    rates = []
    for key, kind in fields.items():
        price = row.get(key)
        if key == "cache_input_price" and price is None:
            continue
        if type(price) not in (float, int) or not math.isfinite(price) or price <= 0:
            raise ValueError(f"Expected a positive finite {key}")
        rates.append((kind, float(price)))
    return rates


def _parse(payload: dict) -> FetchResult:
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or payload.get("success") is not True:
        raise ValueError("Expected a successful TokenLynk response")
    if data.get("site_domain") != "tokenlynk.online" or data.get("currency") != "USD":
        raise ValueError("Unexpected pricing source or currency")
    rows = data.get("models")
    if data.get("price_unit") != "per_1m_tokens" or not isinstance(rows, list):
        raise ValueError("Expected per-million token pricing and a model list")

    active = []
    seen = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get("enabled"), bool):
            raise ValueError("Missing model or enabled flag")
        if not row["enabled"]:
            continue
        name, group = row.get("model_name"), row.get("group_name")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name):
            raise ValueError("Expected a plain model identifier")
        if not isinstance(group, str) or not group.strip():
            raise ValueError("Missing price group")
        if (name, group) in seen:
            raise ValueError("Repeated group and model")
        seen.add((name, group))
        active.append((index, name, group, _rates(row)))
    if not active:
        raise ValueError("No enabled TokenLynk prices")

    groups = sorted({group for _, group in seen})
    ranks = {group: i for i, group in enumerate(groups, 1)}
    counts = Counter(name.casefold() for name, _ in seen)
    now = datetime.now(UTC).isoformat()
    records = []
    for index, name, group, rates in active:
        rank = ranks[group]
        label = f"{name} [group {rank}]" if counts[name.casefold()] > 1 else name
        for unit, price in rates:
            records.append(
                PriceRecord(
                    provider_id=PROVIDER_ID,
                    provider_name=PROVIDER_NAME,
                    raw_model_name=label,
                    channel_type="aggregator",
                    unit=unit,
                    price_usd=price,
                    source_url=SOURCE_URL,
                    captured_at=now,
                    method="json-api",
                    confidence="medium",
                    notes=f"Group {rank} by sorted group name, data.models[{index}] in this snapshot",
                )
            )
    return FetchResult(
        provider_id=PROVIDER_ID,
        captured_at=now,
        raw_model_count=len(rows),
        records=records,
    )


def fetch() -> FetchResult:
    with http_client() as client:
        response = client.get(SOURCE_URL)
        response.raise_for_status()
        return _parse(response.json())
