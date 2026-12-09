"""Offline tests for fetchers.mistral.parse (synthetic docs.mistral.ai payload)."""

from __future__ import annotations

import json

import pytest

from fetchers import mistral


def _card(slug: str, model_ids: list[str], pricing: list[dict], **extra: object) -> dict:
    card = {"slug": slug, "status": "ga", "modelIds": model_ids, "pricing": pricing, "tags": []}
    card.update(extra)
    return card


def _price(direction: str, usd: float, unit: str = "/M Tokens") -> dict:
    return {"direction": direction, "priceUsd": usd, "unit": unit}


def _html(cards: list[dict]) -> str:
    """Wrap cards the way the Next.js flight payload does: one `id:[json]` line per chunk."""
    line = "30:" + json.dumps(["$", "$L32", None, {"models": cards}])
    escaped = json.dumps(line)[1:-1]  # JS string body
    return f'<script>self.__next_f.push([1,"{escaped}"])</script>'


def test_parses_token_prices_and_skips_retired_free_and_non_token_units():
    cards = [
        _card(
            "mistral-large-4-0",
            ["mistral-large-4", "mistral-large-latest"],
            [_price("input", 0.7), _price("inputCached", 0.07), _price("output", 2.1)],
        ),
        _card("old", ["mistral-old"], [_price("input", 1.0)], status="retired"),
        _card("past", ["mistral-past"], [_price("input", 1.0)], status="deprecated", retiredAt="2026-01-31T00:00:00.000Z"),
        _card("free", ["mistral-free"], [_price("input", 0)]),
        _card("ocr", ["mistral-ocr"], [_price("input", 4, "/1000 Pages")]),
        _card("glm", ["zai-glm-5-4"], [_price("input", 1.4)], tags=["third-party"]),
    ]
    records, raw = mistral.parse(_html(cards), today="2026-12-03")

    assert raw == 6
    got = {(r.raw_model_name, r.unit): r.price_usd for r in records}
    assert got == {
        ("mistral-large-4", "per_1m_input_tokens"): 0.7,
        ("mistral-large-4", "per_1m_input_cache_read_tokens"): 0.07,
        ("mistral-large-4", "per_1m_output_tokens"): 2.1,
        ("zai-glm-5-4", "per_1m_input_tokens"): 1.4,
    }
    for r in records:
        assert r.channel_type == "official"
        assert r.method == "dom"
        assert r.source_url == mistral.SOURCE_URL
    glm = next(r for r in records if r.raw_model_name == "zai-glm-5-4")
    assert "third-party" in (glm.notes or "")


def test_raises_when_layout_changes():
    with pytest.raises(ValueError):
        mistral.parse("<html><body>no payload</body></html>")
