"""Check the public feed contract offline, including the downstream alias resolver."""

from __future__ import annotations

import pytest

from fetchers.tokenlynk import SOURCE_URL, _parse
from scripts.build_prices import _resolve_canonical


def model(group: str, **fields: object) -> dict:
    return {
        "group_name": group,
        "model_name": "example-text",
        "enabled": True,
        "input_price": 0.25,
        "output_price": 1,
        "cache_input_price": 0.01,
        **fields,
    }


def feed(*rows: dict, **overrides: object) -> dict:
    return {
        "success": True,
        "data": {
            "site_domain": "tokenlynk.online",
            "currency": "USD",
            "price_unit": "per_1m_tokens",
            "models": list(rows),
            **overrides,
        },
    }


def test_prices_are_usd_per_million_and_cache_writes_do_not_become_reads():
    data = feed(
        model("A", cache_create_price=10, cache_create_price_1h=15),
        model("unavailable", enabled=False, input_price=0.01),
    )
    result = _parse(data)
    assert result.raw_model_count == 2
    assert [(r.unit, r.price_usd) for r in result.records] == [
        ("per_1m_input_tokens", 0.25),
        ("per_1m_output_tokens", 1.0),
        ("per_1m_input_cache_read_tokens", 0.01),
    ]
    for rec in result.records:
        assert rec.method == "json-api" and rec.source_url == SOURCE_URL
        assert rec.captured_at == result.captured_at
        assert rec.channel_type == "aggregator"
        assert rec.raw_model_name == "example-text"
        assert "data.models[0]" in rec.notes


def test_repeated_names_have_distinct_whole_schedules_not_a_first_or_lowest_headline():
    first = model("B", input_price=0.5, output_price=0.7, cache_input_price=None)
    second = model("A", input_price=0.2, output_price=1, cache_input_price=None)
    for order in ((first, second), (second, first)):
        records = _parse(feed(*order)).model_dump()["records"]
        aliases = {"example-text": {"canonical": "example-text", "family": "sample", "tier": 1}}
        resolved = _resolve_canonical(records, aliases)
        assert all(r["canonical_model"] is None for r in resolved)
        assert {(r["raw_model_name"], r["unit"]): r["price_usd"] for r in resolved} == {
            ("example-text [group 1]", "per_1m_input_tokens"): 0.2,
            ("example-text [group 1]", "per_1m_output_tokens"): 1,
            ("example-text [group 2]", "per_1m_input_tokens"): 0.5,
            ("example-text [group 2]", "per_1m_output_tokens"): 0.7,
        }


def test_per_request_does_not_infer_per_image_or_inherit_token_rates():
    flat = model(
        "Flat | promotional text",
        model_name="example-image",
        price_unit="per_request",
        input_price=0.029,
        output_price=None,
        cache_input_price=None,
    )
    [rec] = _parse(feed(flat)).records
    assert rec.price_usd == 0.029
    assert rec.unit == "per_request"
    assert "promotional" not in rec.notes
    assert "|" not in rec.notes


@pytest.mark.parametrize(
    "payload",
    [
        {"success": False, "data": feed(model("abc"))["data"]},
        feed(model("a"), currency="CNY"),
        feed(model("a"), site_domain="example.com"),
        feed(model("a"), price_unit="per_token"),
        feed(model("a", price_unit="per_batch")),
        feed(model("a", price_unit="per_request")),
        feed(model("a"), model("a", output_price=3)),
        feed(model("a", enabled=False)),
        feed(model("a", enabled=1)),
        feed(model("a", model_name="name | another column")),
        feed(model("a", input_price=True)),
        feed(model("a", input_price=float("inf"))),
        feed(model("a", output_price=float("nan"))),
        feed(model("a", output_price=-1)),
        feed(model("a", input_price="0.05")),
        feed(model("a", input_price=0)),
    ],
)
def test_invalid_snapshots_do_not_publish_silent_fallbacks(payload):
    with pytest.raises(ValueError):
        _parse(payload)
