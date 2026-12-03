"""TeamoRouter — models table on the marketing site, no public JSON pricing API.

`/pricing` now returns 308 to `https://teamorouter.com/models`. The old
`article.pf-card` / `b.pf-now` markup is gone. `/api/pricing` is 404 and
`/v1/models` requires an API key, so this fetcher parses the server-rendered
Models table (method: dom).

Input / output / cache cells show the current USD price (the non-struck
figure). Model pages label that pair "Per 1M tokens" — for example GLM-5.4's
platform price is "$0.7 / $2.2", matching the table — so those columns are
recorded as per-1M-token prices. The struck "list" figure is not recorded.
Image rows are labeled "/ image" and are recorded per resolution. A cell that
also says "Context-tiered pricing" still shows one current figure; that
displayed base price is what we store, with a note.
"""

from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser

from ._common import FetchResult, PriceRecord, http_client

PROVIDER_ID = "teamorouter"
PROVIDER_NAME = "TeamoRouter"
SOURCE_URL = "https://teamorouter.com/models"

_TOKEN_COLUMNS = (
    (1, "per_1m_input_tokens"),
    (2, "per_1m_output_tokens"),
    (3, "per_1m_input_cache_read_tokens"),
)

_DOLLAR_RE = re.compile(r"^\$(\d+(?:\.\d+)?)$")
_IMAGE_RE = re.compile(r"^\$(\d+(?:\.\d+)?)\s*/\s*image$")


def _direct_text(node) -> str:
    return (node.text(deep=False, strip=True) or "").strip()


def _current_dollar(td) -> float | None:
    """The single non-struck `$N` in a token-price cell, if there is one."""
    found: list[float] = []
    for span in td.css("span"):
        cls = span.attributes.get("class") or ""
        if "line-through" in cls:
            continue
        match = _DOLLAR_RE.match(_direct_text(span))
        if match:
            found.append(float(match.group(1)))
    if len(found) != 1 or found[0] <= 0:
        return None
    return found[0]


def _image_tiers(td) -> list[tuple[str, float]]:
    """Resolution label plus the current `$N / image` in that tier. List price is ignored."""
    tiers: list[tuple[str, float]] = []
    label: str | None = None
    for span in td.css("span"):
        cls = span.attributes.get("class") or ""
        if "line-through" in cls or "flex-col" in cls or "flex-wrap" in cls or "inline-flex" in cls:
            continue
        text = _direct_text(span)
        if "font-mono" in cls and "font-semibold" not in cls:
            label = text or None
            continue
        match = _IMAGE_RE.match(text)
        if match and label:
            price = float(match.group(1))
            if price > 0:
                tiers.append((label, price))
            label = None
    return tiers


def _join_notes(*parts: str) -> str | None:
    cleaned = [part for part in parts if part]
    return " ".join(cleaned) or None


def parse_models_html(html: str, *, source_url: str = SOURCE_URL) -> tuple[list[PriceRecord], int]:
    """Extract priced models from the Models table. Returns (records, raw_model_count)."""
    tree = LexborHTMLParser(html)
    rows = tree.css("table[aria-label='Models'] tr.mpz-row")
    if not rows:
        rows = tree.css("table.mpz-table tr.mpz-row")

    seen_names: set[str] = set()
    records: list[PriceRecord] = []
    for row in rows:
        link = row.css_first("th a")
        if link is None:
            continue
        model_name = link.text(strip=True)
        if not model_name:
            continue
        seen_names.add(model_name)
        header = row.css_first("th")
        coming = "Coming soon" in (header.text() if header is not None else "")
        coming_note = "Marked Coming soon on the models table." if coming else ""

        tds = row.css("td")
        image_cell = next((td for td in tds if "/ image" in td.text()), None)
        if image_cell is not None:
            for tier, price in _image_tiers(image_cell):
                records.append(
                    _rec(
                        f"{model_name} ({tier})",
                        "per_image",
                        price,
                        source_url,
                        _join_notes(coming_note),
                    )
                )
            continue

        if len(tds) < 4:
            continue
        for index, unit in _TOKEN_COLUMNS:
            price = _current_dollar(tds[index])
            if price is None:
                continue
            tiered = "Context-tiered pricing" in tds[index].text()
            tiered_note = (
                "Displayed base price; the models table also marks context-tiered pricing."
                if tiered
                else ""
            )
            records.append(
                _rec(model_name, unit, price, source_url, _join_notes(coming_note, tiered_note))
            )

    return records, len(seen_names)


def _rec(model_name: str, unit: str, price: float, source_url: str, notes: str | None) -> PriceRecord:
    return PriceRecord(
        provider_id=PROVIDER_ID,
        provider_name=PROVIDER_NAME,
        raw_model_name=model_name,
        channel_type="mixed",
        unit=unit,  # type: ignore[arg-type]
        price_usd=price,
        source_url=source_url,
        confidence="medium",
        method="dom",
        notes=notes,
    )


def fetch() -> FetchResult:
    with http_client() as client:
        response = client.get(SOURCE_URL)
        response.raise_for_status()

    records, raw_model_count = parse_models_html(response.text, source_url=SOURCE_URL)
    return FetchResult(
        provider_id=PROVIDER_ID,
        records=records,
        raw_model_count=raw_model_count,
    )
