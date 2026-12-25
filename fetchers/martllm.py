"""MartLLM — public /api/v1/public/prices endpoint, no auth.

A marketplace in front of third-party providers: several sellers offer each
model and the request is billed at the cheapest live offer, so the numbers here
are the current floor rather than a list price. Text prices are already quoted
per 1M tokens, which is this repo's unit, so no rescaling is applied.
"""

from __future__ import annotations

from ._common import FetchResult, PriceRecord, http_client

PROVIDER_ID = "martllm"
PROVIDER_NAME = "MartLLM"
SOURCE_URL = "https://api.martllm.com/api/v1/public/prices"


def fetch() -> FetchResult:
    with http_client() as c:
        # offset is ignored (the same first page always comes back), but the
        # type filter is honoured, so ask for text rows and get all of them.
        r = c.get(SOURCE_URL, params={"limit": 1000, "type": "text"})
        r.raise_for_status()
        payload = r.json()

    models = payload.get("models", [])
    records: list[PriceRecord] = []
    for m in models:
        model_id = m.get("id")
        if not model_id:
            continue
        if m.get("type") != "text":
            continue  # media prices use per-job units, not tokens
        for field, unit in (("input_per_m", "per_1m_input_tokens"), ("output_per_m", "per_1m_output_tokens")):
            value = m.get(field)
            if value is None or float(value) <= 0:
                continue
            records.append(
                PriceRecord(
                    provider_id=PROVIDER_ID,
                    provider_name=PROVIDER_NAME,
                    raw_model_name=model_id,
                    channel_type="mixed",
                    unit=unit,
                    price_usd=float(value),
                    source_url=SOURCE_URL,
                    method="json-api",
                )
            )

    return FetchResult(provider_id=PROVIDER_ID, records=records, raw_model_count=len(models))
