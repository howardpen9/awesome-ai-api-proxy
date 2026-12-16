"""Fetcher and pipeline fixes for the 2026-12-03 price refresh."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fetchers._common import FetchResult, PriceRecord
from fetchers._new_api import NEW_API_BASE_USD_PER_1M, _ratio_for_model
from fetchers.teamorouter import parse_models_html
from fetchers.wappkit import fetch as fetch_wappkit
from scripts.build_prices import carry_forward_failed_providers
from scripts.scrape import require_priced_records, run_fetcher

REPO = Path(__file__).resolve().parents[1]
ATLAS_SNAPSHOT = REPO / "data" / "snapshots" / "2026-10-22" / "atlascloud.json"

_TEAMOROUTER_HTML = """
<table aria-label="Models" class="mpz-table">
  <tbody>
    <tr class="mpz-row">
      <th scope="row"><a href="/models/glm-5.4">GLM-5.4</a><span>50% off</span></th>
      <td>1M</td>
      <td>
        <span class="line-through">$1.4</span>
        <span class="font-semibold">$0.7</span>
      </td>
      <td>
        <span class="line-through">$4.4</span>
        <span class="font-semibold">$2.2</span>
      </td>
      <td><span class="font-semibold">$0.13</span></td>
    </tr>
    <tr class="mpz-row">
      <th scope="row"><a href="/models/claude-opus-5.6">Claude Opus 5.6</a><span>Coming soon</span></th>
      <td>Not announced</td>
      <td>Not announced</td>
      <td>Not announced</td>
      <td>Not announced</td>
    </tr>
    <tr class="mpz-row">
      <th scope="row"><a href="/models/gpt-6.2-astra">GPT 6.2 Astra</a></th>
      <td>1M</td>
      <td>
        <span class="line-through">$8</span>
        <span class="font-semibold">$1.28</span>
        <span>Context-tiered pricing</span>
      </td>
      <td><span class="font-semibold">$6.4</span></td>
      <td><span class="font-semibold">$0.064</span></td>
    </tr>
    <tr class="mpz-row">
      <th scope="row"><a href="/models/gpt-image-2">GPT Image 2</a></th>
      <td>Per image</td>
      <td colspan="2">
        <span class="flex flex-wrap">
          <span class="w-6 font-mono">1K</span>
          <span class="font-semibold">$0.02/ image</span>
          <span class="line-through">List $0.20</span>
        </span>
        <span class="flex flex-wrap">
          <span class="w-6 font-mono">4K</span>
          <span class="font-semibold">$0.0952/ image</span>
          <span class="line-through">List $0.20</span>
        </span>
      </td>
    </tr>
    <tr class="mpz-row">
      <th scope="row">
        <a href="/models/mistral-large-4">Mistral Large 4</a><span>Coming soon</span>
      </th>
      <td>1M</td>
      <td><span class="font-semibold">$0.7</span></td>
      <td><span class="font-semibold">$2.1</span></td>
      <td><span class="font-semibold">$0</span></td>
    </tr>
  </tbody>
</table>
"""


def _by_key(records: list[PriceRecord]) -> dict[tuple[str, str], PriceRecord]:
    return {(rec.raw_model_name, rec.unit): rec for rec in records}


def test_teamorouter_table_extracts_current_prices_not_list_prices():
    records, raw_count = parse_models_html(_TEAMOROUTER_HTML)
    assert raw_count == 5
    priced = _by_key(records)

    glm_in = priced[("GLM-5.4", "per_1m_input_tokens")]
    assert glm_in.price_usd == 0.7
    assert priced[("GLM-5.4", "per_1m_output_tokens")].price_usd == 2.2
    assert priced[("GLM-5.4", "per_1m_input_cache_read_tokens")].price_usd == 0.13
    assert all(rec.price_usd not in {1.4, 4.4} for rec in records)
    assert ("Claude Opus 5.6", "per_1m_input_tokens") not in priced

    astra = priced[("GPT 6.2 Astra", "per_1m_input_tokens")]
    assert astra.price_usd == 1.28
    assert "context-tiered" in (astra.notes or "").lower()
    assert priced[("GPT 6.2 Astra", "per_1m_output_tokens")].notes is None

    assert priced[("GPT Image 2 (1K)", "per_image")].price_usd == 0.02
    assert priced[("GPT Image 2 (4K)", "per_image")].price_usd == 0.0952
    assert all(rec.price_usd != 0.20 for rec in records)

    coming = priced[("Mistral Large 4", "per_1m_input_tokens")]
    assert coming.price_usd == 0.7
    assert "Coming soon" in (coming.notes or "")
    assert ("Mistral Large 4", "per_1m_input_cache_read_tokens") not in priced


_WAPPKIT_PAYLOAD = {
    "success": True,
    "group_ratio": {"Codex-Plus": 0.1, "Codex-Pro": 0.31},
    "data": [
        {
            "model_name": "gpt-5.5",
            "quota_type": 0,
            "model_ratio": 0.357,
            "completion_ratio": 6,
            "model_price": 0,
            "enable_groups": ["Codex-Pro", "Codex-Plus"],
        },
        {
            "model_name": "gpt-5.4",
            "quota_type": 0,
            "model_ratio": 0.17875,
            "completion_ratio": 6,
            "model_price": 0,
            "enable_groups": ["Codex-Pro", "Codex-Plus"],
        },
    ],
}


class _Response:
    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return _WAPPKIT_PAYLOAD


class _Client:
    def __enter__(self) -> _Client:
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def get(self, url: str) -> _Response:
        assert url == "https://api.wappkit.com/api/pricing"
        return _Response()


def test_wappkit_records_both_current_groups(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("fetchers._new_api.http_client", lambda *args, **kwargs: _Client())
    result = fetch_wappkit()
    assert result.raw_model_count == 2
    assert len(result.records) == 8
    assert all("救急" not in (rec.notes or "") for rec in result.records)

    by_note = {
        (rec.raw_model_name, rec.unit, rec.notes): rec.price_usd for rec in result.records
    }
    assert by_note[("gpt-5.4", "per_1m_input_tokens", "group Codex-Pro")] == pytest.approx(
        0.17875 * NEW_API_BASE_USD_PER_1M * 0.31
    )
    assert by_note[("gpt-5.4", "per_1m_output_tokens", "group Codex-Pro")] == pytest.approx(
        0.17875 * 6 * NEW_API_BASE_USD_PER_1M * 0.31
    )
    assert by_note[("gpt-5.4", "per_1m_input_tokens", "group Codex-Plus")] == pytest.approx(
        0.17875 * NEW_API_BASE_USD_PER_1M * 0.1
    )
    assert by_note[("gpt-5.5", "per_1m_input_tokens", "group Codex-Plus")] == pytest.approx(
        0.357 * NEW_API_BASE_USD_PER_1M * 0.1
    )
    gpt54 = [rec.notes for rec in result.records if rec.raw_model_name == "gpt-5.4"]
    assert gpt54[0] == "group Codex-Pro"


def test_per_enable_group_is_not_a_wappkit_group_price():
    model = _WAPPKIT_PAYLOAD["data"][1]
    ratio = _ratio_for_model(
        model,
        _WAPPKIT_PAYLOAD["group_ratio"],
        group=None,
        per_enable_group=True,
        uniform_ratio=1.0,
    )
    assert ratio == 1.0
    assert ratio not in {0.31, 0.1}


def test_require_priced_records_rejects_empty_success():
    require_priced_records(
        FetchResult(provider_id="ok", records=[_record("ok")], raw_model_count=1)
    )
    with pytest.raises(RuntimeError, match="raw_model_count=0"):
        require_priced_records(
            FetchResult(provider_id="teamorouter", records=[], raw_model_count=0)
        )
    with pytest.raises(RuntimeError, match="records=0"):
        require_priced_records(
            FetchResult(provider_id="wappkit", records=[], raw_model_count=2)
        )


def test_empty_fetch_writes_error_not_ok_snapshot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("scripts.scrape.SNAPSHOTS_DIR", tmp_path)

    def _empty() -> FetchResult:
        return FetchResult(provider_id="wappkit", records=[], raw_model_count=2)

    monkeypatch.setattr("scripts.scrape.get_fetcher", lambda provider_id: _empty)
    stale = tmp_path / datetime.now(UTC).date().isoformat()
    stale.mkdir()
    (stale / "wappkit.json").write_text("{}\n", encoding="utf-8")

    assert run_fetcher("wappkit", "Wappkit API") is False
    errors = list(tmp_path.rglob("*.error.json"))
    assert len(errors) == 1
    body = json.loads(errors[0].read_text(encoding="utf-8"))
    assert body["error_type"] == "EmptyPriceSnapshot"
    assert body["provider_id"] == "wappkit"
    assert "raw_model_count=2" in body["error_message"]
    assert not list(tmp_path.rglob("wappkit.json"))


def _record(provider_id: str, price: float = 1.25) -> PriceRecord:
    return PriceRecord(
        provider_id=provider_id,
        provider_name=provider_id,
        raw_model_name="demo",
        unit="per_1m_input_tokens",
        price_usd=price,
        source_url="https://example.com/pricing",
        method="json-api",
    )


def test_carry_forward_keeps_atlas_rows_and_skips_unscraped_bltcy(tmp_path: Path):
    day = tmp_path / "2026-12-03"
    day.mkdir()
    (day / "atlascloud.error.json").write_text(
        json.dumps(
            {
                "provider_id": "atlascloud",
                "captured_at": "2026-12-03T00:00:00+00:00",
                "error_type": "HTTPStatusError",
                "error_message": "Client error '401 Unauthorized'",
            }
        ),
        encoding="utf-8",
    )
    previous = json.loads(ATLAS_SNAPSHOT.read_text(encoding="utf-8"))
    carried = carry_forward_failed_providers(
        day,
        [],
        snapshots_root=REPO / "data" / "snapshots",
    )
    atlas = [rec for rec in carried if rec["provider_id"] == "atlascloud"]
    assert len(atlas) == 374
    assert len(previous["records"]) == 374
    assert not any(rec["provider_id"] == "bltcy" for rec in carried)
    for old, new in zip(previous["records"], atlas, strict=True):
        assert new["price_usd"] == old["price_usd"]
        assert new["raw_model_name"] == old["raw_model_name"]
        assert new["unit"] == old["unit"]
        assert new["captured_at"] == old["captured_at"]
        assert new["source_url"] == old["source_url"]
        assert new["carried_forward"] is True
        assert new["carried_forward_from"] == "2026-10-22"
        assert new["carried_forward_error_type"] == "HTTPStatusError"
        assert "Not a freshly scraped price." in new["notes"]
        assert "data/snapshots/2026-10-22/atlascloud.json" in new["notes"]
