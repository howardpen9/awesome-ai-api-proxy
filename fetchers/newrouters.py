"""NewRouters — public JSON pricing at /v1/public-model-pricing.

The endpoint returns {"data": [...]} where each model has "kind" (llm | media),
"availability" and a list of pricing "rules". Each rule carries the platform
price in "platform_usd" and a "unit":
  per_million_tokens   -> per_1m_input_tokens / per_1m_output_tokens /
                          per_1m_input_cache_read_tokens, chosen by rule "key"
  per_request          -> per_image for image models, otherwise per_request
  per_generated_second -> per_second
Reasoning-token rules are skipped because the record schema has no reasoning
unit. Rules without a platform price are skipped. The official reference price
("official_usd") is not recorded; only the platform price is.
"""

from __future__ import annotations

from ._common import FetchResult, PriceRecord, http_client

PROVIDER_ID = "newrouters"
PROVIDER_NAME = "NewRouters"
SOURCE_URL = "https://newrouters.com/v1/public-model-pricing"
MEDIA_MODELS_URL = "https://newrouters.com/v1/media-models"


def _token_unit(key: str) -> str | None:
    k = key.lower()
    if k.startswith("cached-input") or k.startswith("cache"):
        return "per_1m_input_cache_read_tokens"
    if k.startswith("input"):
        return "per_1m_input_tokens"
    if k.startswith("output"):
        return "per_1m_output_tokens"
    return None


def _unit(rule: dict, media_type: str | None) -> str | None:
    unit = rule.get("unit")
    if unit == "per_million_tokens":
        return _token_unit(str(rule.get("key", "")))
    if unit == "per_request":
        return "per_image" if media_type == "image" else "per_request"
    if unit == "per_generated_second":
        return "per_second"
    return None


def parse(payload: dict, media_types: dict[str, str]) -> list[PriceRecord]:
    records: list[PriceRecord] = []
    for model in payload.get("data", []):
        if model.get("availability") not in (None, "enabled"):
            continue
        name = model.get("model")
        if not name:
            continue
        for rule in model.get("rules") or []:
            price = rule.get("platform_usd")
            if price in (None, ""):
                continue
            unit = _unit(rule, media_types.get(name))
            if unit is None:
                continue
            label = rule.get("label") or rule.get("key") or ""
            raw = f"{name} ({label})" if label and rule.get("when") else name
            note = f"comparison_status={rule.get('comparison_status')}" if rule.get("comparison_status") else None
            records.append(
                PriceRecord(
                    provider_id=PROVIDER_ID,
                    provider_name=PROVIDER_NAME,
                    raw_model_name=raw,
                    channel_type="unknown",
                    unit=unit,  # type: ignore[arg-type]
                    price_usd=float(price),
                    source_url=SOURCE_URL,
                    confidence="high",
                    method="json-api",
                    notes=note,
                )
            )
    return records


def fetch() -> FetchResult:
    with http_client() as client:
        response = client.get(SOURCE_URL)
        response.raise_for_status()
        payload = response.json()
        media_types: dict[str, str] = {}
        try:
            media = client.get(MEDIA_MODELS_URL)
            media.raise_for_status()
            media_types = {m["model"]: m.get("type") for m in media.json().get("data", []) if m.get("model")}
        except Exception:  # media types only refine per_request -> per_image
            media_types = {}
    records = parse(payload, media_types)
    return FetchResult(
        provider_id=PROVIDER_ID,
        records=records,
        raw_model_count=len(payload.get("data", [])),
    )
