"""Wappkit API — new-api fork. Thin wrapper over fetchers._new_api.

Public /api/pricing has no flat `default` group. On 2026-12-03 every published
model is enabled in both Codex-Pro and Codex-Plus. The previous group name
`Codex-Pro(救急)` is no longer present.

`per_enable_group` is the wrong switch for this payload: a model in more than
one known group is priced at ratio 1, which is neither group's ratio. Record
both published groups. Codex-Pro is emitted first so the comparison table,
which keeps one price per model, shows that group (the successor of the old
Codex-Pro pool). Codex-Plus is still stored; `notes` names the group.
"""

from __future__ import annotations

from ._common import FetchResult
from ._new_api import fetch_new_api

PROVIDER_ID = "wappkit"
PROVIDER_NAME = "Wappkit API"
SOURCE_URL = "https://api.wappkit.com/api/pricing"
DISPLAY_URL = "https://api.wappkit.com"
# Order matters: the price table keeps the first record per model.
_GROUPS = ["Codex-Pro", "Codex-Plus"]


def fetch() -> FetchResult:
    return fetch_new_api(
        provider_id=PROVIDER_ID,
        provider_name=PROVIDER_NAME,
        pricing_api_url=SOURCE_URL,
        public_pricing_url=DISPLAY_URL,
        channel_type="mixed",
        group=None,
        groups=_GROUPS,
    )
