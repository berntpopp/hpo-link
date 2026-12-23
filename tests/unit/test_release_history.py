"""The prebuilt database stays discoverable however long the release history grows."""

from __future__ import annotations

import httpx
import respx

from hpo_link.ingest.release import find_prebuilt_asset
from tests.unit.test_release import (
    _GH_RELEASES_URL,
    _MANIFEST_URL,
    _make_tiny_sqlite_zst,
    _mock_manifest,
    _mock_releases_list,
)


@respx.mock
def test_long_release_history_does_not_hide_the_prebuilt_database() -> None:
    """The release list is far larger than a manifest and must not share its ceiling."""
    zst_bytes, sha256 = _make_tiny_sqlite_zst()
    history = [{"tag_name": f"v0.{n}.0", "body": "x" * 10_000, "assets": []} for n in range(60)]
    route = respx.get(_GH_RELEASES_URL).mock(
        return_value=httpx.Response(200, json=history + _mock_releases_list(sha256, zst_bytes))
    )
    respx.get(_MANIFEST_URL).mock(
        return_value=httpx.Response(200, json=_mock_manifest(sha256, zst_bytes))
    )

    with httpx.Client(follow_redirects=False) as client:
        assert find_prebuilt_asset(client) is not None
    assert route.calls.last.request.url.params["per_page"] == "100"
