# Mistral official API vs relays in China, Taiwan and Southeast Asia

Snapshot date: **2026-12-03** (UTC). Prices are USD per 1M tokens unless stated.
Every figure below gives its `source_url`, `captured_at` and `method`. Anything
we could not check from a stated vantage point is marked **unverified**, and
operator statements are marked **(claimed)**.

Machine-readable sources for this page:

- Official Mistral list prices: [`data/snapshots/2026-12-03/mistral.json`](../data/snapshots/2026-12-03/mistral.json),
  from the `mistral` fetcher ([`fetchers/mistral.py`](../fetchers/mistral.py)).
  That directory contains only this snapshot. Relay rows below are cited on
  each line (`source_url`, `captured_at`, `method`) and are not copied into
  [`data/prices.latest.json`](../data/prices.latest.json). That file is still
  the 2026-10-22 catalogue.
- Reachability: [`data/reachability/2026-12-03-mistral.json`](../data/reachability/2026-12-03-mistral.json),
  with one record per probe and the Globalping measurement IDs.

## TL;DR

1. **Official Mistral list prices** (Standard tier) are public and need no
   login. Mistral Large 4 costs $0.70 input, $0.07 cached input and $2.10
   output. Mistral Small 4 costs $0.15 input and $0.60 output.
2. **No relay in this catalogue sells Mistral below the official list
   price.** Two catalogued gateways that publish Mistral prices
   (OpenRouter, UnoRouter) charge exactly the official price. One China-facing
   aggregator outside the catalogue (302.AI) charges about 3–4× the official
   price.
3. **None of the 15 `china_relays` entries publicly prices a Mistral model.**
   UiUiAPI defines a "Mistral" vendor in its public `/api/pricing`, but
   lists 0 models under it. TeamoRouter lists Mistral Large 4 as "Coming
   soon".
4. **The official API was not reachable from any of the 10 mainland-China
   probes.** It was reachable from all 27 probes in Hong Kong, Taiwan and
   Southeast Asia. In China, 9 of 10 resolvers returned non-Mistral IPs
   (Facebook, Twitter, Dropbox and Azure ranges). That pattern is consistent
   with DNS-level interference. `openrouter.ai` was reachable from all 10 CN
   probes. This is a single snapshot, not an SLA. See the caveats below.

## 1. Official Mistral list prices

- `source_url`: https://docs.mistral.ai/models (the fetcher reads the
  server-rendered model catalogue). The same figures appear in the human
  pricing table at https://docs.mistral.ai/inference/pricing, which
  https://mistral.ai/pricing/api/ redirects to.
- `captured_at`: 2026-12-03T01:08:45Z
- `method`: `dom`. This is a public HTML page with no auth. The fetcher parses
  the embedded JSON model cards.

| Model (API id) | Status | Input | Cached input | Output |
|---|---|---:|---:|---:|
| `mistral-large-4` (alias `mistral-large-latest`) | GA | 0.70 | 0.07 | 2.10 |
| `mistral-large-2512` (Large 3) | deprecated, retires 2027-04-30 | 0.50 | — | 1.50 |
| `mistral-medium-3-5` | deprecated, retires 2027-04-30 | 1.50 | — | 7.50 |
| `mistral-small-2603` (Small 4, alias `mistral-small-latest`) | GA | 0.15 | — | 0.60 |
| `ministral-14b-2512` | GA | 0.20 | — | 0.20 |
| `ministral-8b-2512` | GA | 0.15 | — | 0.15 |
| `ministral-3b-2512` | GA | 0.10 | — | 0.10 |
| `codestral-2508` | deprecated, retires 2026-12-31 | 0.30 | — | 0.90 |
| `voxtral-small-2507` (text tokens) | GA | 0.10 | — | 0.30 |
| `mistral-embed-2312` | GA | 0.10 | — | — |
| `codestral-embed-2505` | GA | 0.15 | — | — |

The pricing page also says the following. We report these statements but
did not test them.

- Batch processing costs 50% less, and cached input costs up to 90% less.
- Mistral offers EU and US regional endpoints at +10%.
- Pricing has Standard, Batch and Priority tiers.

Mistral also serves third-party models on its own API, such as GLM-5.4 and
DeepSeek V4.1 Flash. The fetcher keeps them and flags them in `notes`. They
are left out of this comparison.

> The FAQ on https://mistral.ai/pricing still uses "Mistral Large costs $0.5
> /M in and $1.5 /M out" as its example. That figure is the Large 3
> (`mistral-large-2512`) price, not the Large 4 price.

## 2. Relays and gateways that actually list Mistral models

We checked:

- every catalogued price fetcher, through `python -m scripts.scrape` on
  2026-12-03;
- the public new-api `/api/pricing` endpoint of every `china_relays` and
  `global_gateways` entry;
- the public HTML of the relays without a JSON price endpoint.

All checks ran from the host described in §3.

### Mistral Large 4 (input / output)

| Provider | Region / section | Input | Output | vs official | captured_at | method | source_url |
|---|---|---:|---:|---|---|---|---|
| **Mistral (official)** | first-party | 0.70 | 2.10 | — | 2026-12-03T01:08:45Z | dom | https://docs.mistral.ai/models |
| OpenRouter | global gateway | 0.70 | 2.10 | 1.00× | 2026-12-03T01:08:45Z | json-api | https://openrouter.ai/api/v1/models |
| UnoRouter | global gateway (new-api) | 0.70 | 2.10 | 1.00× | 2026-12-03T01:08:50Z | json-api | https://api.unorouter.ai/api/pricing |
| 302.AI (`mistral-large-latest`) | China-facing aggregator, **not in catalogue**; operator region unverified | 2.20 | 6.60 | 3.1× | 2026-12-03T01:10Z | manual (HTML read) | https://302.ai/product/detail/mistral-large-latest |

302.AI's page describes the model behind `mistral-large-latest` as
Mistral-Large-2512 (Large 3). Against the official Large 3 price ($0.50 /
$1.50), 302.AI's price is **4.4×**. We have not checked which model it
actually serves.

### Other Mistral models with relay prices

| Model | Official in / out | OpenRouter | UnoRouter |
|---|---|---|---|
| Mistral Small 4 (`mistral-small-2603`) | 0.15 / 0.60 | 0.15 / 0.60 | — |
| Mistral Large 3 (`mistral-large-2512`) | 0.50 / 1.50 | 0.50 / 1.50 | `mistral-large-3` 0.50 / 1.50 |
| Mistral Medium 3.5 | 1.50 / 7.50 | 1.50 / 7.50 | — |
| Ministral 3 14B / 8B / 3B | 0.20 / 0.15 / 0.10 (in = out) | same | — |
| Codestral 2508 | 0.30 / 0.90 | 0.30 / 0.90 | — |

All rows were captured on 2026-12-03 by the same fetchers as the table above.
UnoRouter's public `/api/pricing` also lists `mistral-small`,
`mistral-small:free`, `mistral-small-3.2:free`, `mistral-embed:free` and
`codestral-latest:free`. It is unclear which Mistral release the unversioned
`mistral-small` name points to, so it is not lined up with an official row.

### China relays (`china_relays` section): no public Mistral pricing found

| Relay | What we could see (2026-12-03) | method |
|---|---|---|
| UiUiAPI | `/api/pricing` defines vendor id 20 "Mistral" but lists **0 models** under it, among 258 models total | json-api (https://api1.uiuiapi.com/api/pricing) |
| TeamoRouter | `/models` lists Mistral Large 4 as **"Coming soon"** and quotes the official $0.7 / $2.1 as the reference price. The existing `teamorouter` fetcher returned 0 records on its `/pricing` page this run | dom (https://teamorouter.com/models) |
| Yunwu | `/api/pricing` returns `data: []` to anonymous callers, so the model list is not public | json-api |
| Wappkit | `/api/pricing` lists 2 models, neither Mistral | json-api |
| bltcy | `status: inactive` (not scraped). The 2026-10-22 snapshot had `mistral-medium` per-request only | — |
| No.1-API, DMXAPI, MKEAI, GPTGOD, CloseAI, XuanShu, wawazz, TokenDos, DSH API, NiceAI | no public JSON price list, or a client-rendered site with no model list in the HTML; **unverified** whether they offer Mistral | dom (HTML grep) |

### Taiwan and Southeast Asia

The catalogue has **no relay based in Taiwan or Southeast Asia** that lists
Mistral. A web search on 2026-12-03 for Taiwan-based relays selling Mistral
found no station with a public price page. **Unverified**: one search is not
a market survey.

### Price history worth knowing

The 2026-10-22 snapshot already in this repo
([`data/snapshots/2026-10-22/`](../data/snapshots/2026-10-22/)) had:

- OpenRouter `mistralai/mistral-large-4-0` at **$1.36 / $4.18**;
- QuickSilver Pro `mistral-large-4` at **$0.68 / $2.09**, with $0.07 cached.

By 2026-12-03, OpenRouter matched the official $0.70 / $2.10, and QuickSilver
Pro's `pricing.json` no longer lists any Mistral model (86 models in total).
Third-party articles that quote "$1.36 / $4.18" for Large 4 are out of date
against the official page.

## 3. Reachability

### Method

- **Prices and catalogues**: plain HTTPS GETs from the coding host, which
  egresses via Cloudflare `colo=FRA, loc=DE` (Frankfurt), per
  `https://api.mistral.ai/cdn-cgi/trace`. Nothing in this step was probed
  from Asia.
- **Asia vantage points**: [Globalping](https://globalping.io) public probes.
  We sent unauthenticated HTTPS `HEAD` requests with **no API key**. For the
  official API, HTTP 401 means TLS and HTTP reached Mistral's edge. We also
  ran one DNS `A` lookup from CN probes. 37 probes ran per target:
  - 10 in mainland China (CN)
  - 3 in Hong Kong (HK)
  - 5 in Taiwan (TW)
  - 19 in Southeast Asia: 5 in Singapore, 3 in Malaysia, 3 in Thailand, 3 in
    Vietnam, 3 in Indonesia and 2 in the Philippines.
- `captured_at`: 2026-12-03T01:10–01:12Z. Per-probe rows and measurement IDs
  are in
  [`data/reachability/2026-12-03-mistral.json`](../data/reachability/2026-12-03-mistral.json).

### Results (successful HTTP responses / probes; median total ms of successes)

| Target | CN | HK | TW | SEA |
|---|---|---|---|---|
| `api.mistral.ai/v1/models` (expect 401) | **0/10** | 3/3 · 229 ms | 5/5 · 311 ms | 19/19 · 293 ms |
| `docs.mistral.ai/inference/pricing` | **0/10** | 3/3 · 173 ms | 5/5 · 221 ms | 19/19 · 193 ms |
| `openrouter.ai/api/v1/models` | 10/10 · 748 ms | 3/3 · 24 ms | 5/5 · 36 ms | 19/19 · 74 ms |
| `api.unorouter.ai` | 10/10 · 1113 ms | 3/3 · 43 ms | 5/5 · 538 ms | 15/19 · 115 ms |

Details on the CN failures for `api.mistral.ai`:

- 9 of 10 probes timed out on TCP connect after 15 s. The tenth was refused.
- Each CN probe resolved the name to an IP outside Mistral's Cloudflare range,
  10 different IPs in all. A separate DNS `A` measurement found the same
  pattern. 9 of 10 CN resolvers answered with addresses in Facebook
  (157.240.x, 31.13.x), Twitter (104.244.x, 199.59.x, 199.96.x), Dropbox
  (162.125.x) or Azure (52.175.x) ranges.
- The one resolver that returned the correct Cloudflare IPs (Shanghai,
  AS17621) still timed out on TCP in the HTTP test.

The four UnoRouter misses in SEA were probe-side errors. One probe hit a
private-IP rule, one timed out on DNS, one hit a TLS error and one timed out
on TCP.

### What this does and does not show

- It **does** show this: on 2026-12-03, from 10 Globalping probes across 6
  mainland-China ASNs, the official Mistral API and docs could not be reached
  directly. The same endpoints answered normally from HK, TW and SEA.
- It does **not** show any of the following. All of these are **unverified**:
  - that a paid request through OpenRouter or UnoRouter from China returns a
    Mistral completion, since we sent no keys;
  - which upstream those gateways use for Mistral;
  - whether Mistral's or the gateways' terms allow use from a given country;
  - how results differ on residential or mobile networks.
- Globalping probes are volunteer-hosted, and many sit in data centres. One
  snapshot is not an availability SLA. Re-run it before quoting it.

## Reproduce

```bash
pip install -e ".[dev]"
python -m scripts.validate
pytest tests/test_mistral_fetcher.py
```

Do not run `python -m scripts.build_prices` while
`data/snapshots/2026-12-03/` contains only `mistral.json`. That command
rebuilds `prices.latest` from the newest snapshot day and would replace the
2026-10-22 catalogue with the Mistral rows alone. A full price refresh is a
separate change.

To repeat the reachability probe, POST to
`https://api.globalping.io/v1/measurements` with
`{"type":"http","target":"api.mistral.ai","locations":[{"country":"CN","limit":10}],"measurementOptions":{"protocol":"HTTPS","request":{"method":"HEAD","path":"/v1/models"}}}`.
No account is needed for small volumes.

---

## 摘要（繁體中文）

- Mistral 官方 API（Standard）：Mistral Large 4 輸入 $0.70、快取輸入 $0.07、輸出 $2.10；Small 4 為 $0.15 / $0.60（每 1M tokens）。來源 https://docs.mistral.ai/models ，2026-12-03 擷取，method `dom`。
- 本目錄中有公開 Mistral 價格的 OpenRouter、UnoRouter 皆與官方同價；目錄外的 302.AI `mistral-large-latest` 為 $2.2 / $6.6（約官方 3–4 倍）。`china_relays` 沒有任何一站公開標出 Mistral 價格（UiUiAPI 有 Mistral 分類但 0 個模型；TeamoRouter 標示 Large 4「Coming soon」）。台灣與東南亞：目錄內沒有提供 Mistral 的在地中轉站，未查證。
- 可連性（Globalping，無金鑰，2026-12-03）：`api.mistral.ai` 在中國大陸 10 個探針 0 個連上（9/10 DNS 回應非 Mistral IP，符合 DNS 層干擾的特徵）；香港、台灣、東南亞 27/27 可連。`openrouter.ai` 中國 10/10 可連。未驗證：經中轉實際付費呼叫 Mistral 是否成功、上游來源、服務條款是否允許。

## 摘要（简体中文）

- Mistral 官方 API（Standard）：Mistral Large 4 输入 $0.70、缓存输入 $0.07、输出 $2.10；Small 4 为 $0.15 / $0.60（每 1M tokens）。来源 https://docs.mistral.ai/models ，2026-12-03 抓取，method `dom`。
- 本目录中公开 Mistral 价格的 OpenRouter、UnoRouter 均与官方同价；目录外的 302.AI `mistral-large-latest` 为 $2.2 / $6.6（约官方 3–4 倍）。`china_relays` 没有任何一站公开标出 Mistral 价格（UiUiAPI 有 Mistral 分类但 0 个模型；TeamoRouter 标注 Large 4「Coming soon」）。台湾与东南亚：目录内没有提供 Mistral 的本地中转站，未核实。
- 可连性（Globalping，无密钥，2026-12-03）：`api.mistral.ai` 在中国大陆 10 个探针 0 个连通（9/10 DNS 返回非 Mistral IP，符合 DNS 层干扰特征）；香港、台湾、东南亚 27/27 可连。`openrouter.ai` 中国 10/10 可连。未核实：经中转实际付费调用 Mistral 是否成功、上游来源、服务条款是否允许。
