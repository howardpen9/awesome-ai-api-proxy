"""ChaseLux (追光API) — sub2api-family public grouped-price JSON API.

GET https://chaselux.com/api/v1/model-plaza (no auth) returns:

    {"code": 0, "data": {"groups": [
        {"id": 18, "name": "GPT | 福利丨0.1x", "platform": "openai",
         "rate_multiplier": 0.1,
         "models": [{"name": "gpt-5.6-sol",
                     "pricing": {"billing_mode": "token",
                                 "input_price": 5e-06, "output_price": 3e-05,
                                 "cache_read_price": 5e-07, ...}}]}]}}

The `pricing.*_price` fields are **base (upstream) per-token USD prices**; the
customer-facing price is base × group.rate_multiplier (verified against the
model-plaza page: claude-fable-5 base $10/M × 0.12 = $1.2/M displayed).
Mirrors _new_api.py's multi-group convention: one record per group × model ×
unit, notes carry the group so records stay distinguishable.
"""

from __future__ import annotations

from ._common import FetchResult, PriceRecord, http_client, per_token_to_per_1m

PROVIDER_ID = "chaselux"
PROVIDER_NAME = "追光API (ChaseLux)"
SOURCE_URL = "https://chaselux.com/api/v1/model-plaza"

_TOKEN_FIELDS = (
    ("input_price", "per_1m_input_tokens"),
    ("output_price", "per_1m_output_tokens"),
    ("cache_read_price", "per_1m_input_cache_read_tokens"),
)


def fetch() -> FetchResult:
    with http_client() as c:
        r = c.get(SOURCE_URL)
        r.raise_for_status()
        payload = r.json()

    groups = (payload.get("data") or {}).get("groups") or []
    records: list[PriceRecord] = []
    raw_model_count = 0

    for g in groups:
        gname = str(g.get("name") or "").strip() or f"group-{g.get('id')}"
        rate_raw = g.get("rate_multiplier")
        try:
            rate = float(rate_raw) if rate_raw is not None else 1.0
        except (TypeError, ValueError):
            rate = 1.0
        note = f"group {gname} ({rate:g}x of base)"

        models = g.get("models") or []
        raw_model_count += len(models)
        for m in models:
            name = str(m.get("name") or "").strip()
            if not name:
                continue
            p = m.get("pricing") or {}
            mode = p.get("billing_mode") or "token"
            for field, unit in _TOKEN_FIELDS:
                v = p.get(field)
                if v is None or float(v) <= 0:
                    continue
                if mode != "token":
                    continue  # image/video-style rows are per-request, handled below
                records.append(_rec(name, unit, per_token_to_per_1m(float(v)) * rate, note))
            req = p.get("per_request_price")
            if req is not None and float(req) > 0:
                records.append(_rec(name, "per_request", float(req) * rate, note))

    return FetchResult(
        provider_id=PROVIDER_ID,
        records=records,
        raw_model_count=raw_model_count,
    )


def _rec(name: str, unit: str, price: float, notes: str) -> PriceRecord:
    return PriceRecord(
        provider_id=PROVIDER_ID,
        provider_name=PROVIDER_NAME,
        raw_model_name=name,
        channel_type="mixed",
        unit=unit,  # type: ignore[arg-type]
        price_usd=round(price, 8),
        source_url=SOURCE_URL,
        method="json-api",
        notes=notes,
    )
