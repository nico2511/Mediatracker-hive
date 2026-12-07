"""Client Jellyfin factice partagé par les tests (aucun accès réseau)."""

from __future__ import annotations

from typing import Any


class StubJellyfinClient:
    """Remplace JellyfinClient : réponses stables, compteurs optionnels."""

    calls: dict[str, int] = {"client": 0, "series_index": 0, "user_items": 0}

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        user_id: str | None = None,
        **_kwargs: Any,
    ) -> None:
        del user_id
        self.base_url = (base_url or "").rstrip("/") or None
        self.api_key = api_key or None
        type(self).calls["client"] += 1

    def configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    def close(self) -> None:
        return None

    def system_info(self) -> dict:
        return {"ServerName": "stub-jellyfin", "Version": "10.10.0"}

    def users(self) -> list[dict]:
        return [{"Id": "user-1", "Name": "nico"}]

    def virtual_folders(self) -> list[dict]:
        return []

    def mark_played(self, user_id: str, item_id: str) -> None:
        del user_id, item_id

    def mark_unplayed(self, user_id: str, item_id: str) -> None:
        del user_id, item_id

    def refresh_library(self) -> None:
        return None

    def scheduled_tasks(self) -> list[dict]:
        return []

    def refresh_item(self, item_id: str, *, replace_metadata: bool = False) -> None:
        del item_id, replace_metadata

    def apply_remote_search(self, item_id: str, result: dict) -> None:
        del item_id, result

    def update_item(self, item_id: str, payload: dict) -> None:
        del item_id, payload

    def notify_updated(self, paths: list[str], update_type: str = "Created") -> None:
        del paths, update_type

    def catalog_items(self, user_id: str, *, since: str | None = None) -> list[dict]:
        del user_id, since
        return []

    def search_series(self, user_id: str, term: str) -> list[dict]:
        del user_id, term
        return []

    def user_items(self, user_id: str) -> list[dict]:
        del user_id
        type(self).calls["user_items"] += 1
        return []

    def series_index(self, user_id: str) -> dict[str, dict]:
        del user_id
        type(self).calls["series_index"] += 1
        return {}


def reset_jellyfin_stub_calls() -> None:
    StubJellyfinClient.calls = {"client": 0, "series_index": 0, "user_items": 0}


_JELLYFIN_CLIENT_PATCH_TARGETS = (
    # Module d'origine + importeurs au top-level (référence figée sur la vraie classe).
    "mediatracker.integrations.jellyfin.JellyfinClient",
    "mediatracker.integrations.jellyfin_sync.JellyfinClient",
    "mediatracker.health_report.JellyfinClient",
    "mediatracker.api.v1.jellyfin.JellyfinClient",
    "mediatracker.library.jellyfin_align.JellyfinClient",
    "mediatracker.library.jellyfin_push.JellyfinClient",
)

_JELLYFIN_LOCAL_MARKER = "jellyfin.local"


def reject_jellyfin_local_url(url: object) -> None:
    target = str(url)
    if _JELLYFIN_LOCAL_MARKER in target:
        raise AssertionError(f"Accès réseau Jellyfin interdit dans les tests : {target}")


def block_jellyfin_local_http(monkeypatch) -> None:
    import httpx

    original_client_request = httpx.Client.request
    original_client_send = httpx.Client.send
    original_async_request = httpx.AsyncClient.request
    original_async_send = httpx.AsyncClient.send

    def guarded_client_request(self, method, url, *args, **kwargs):
        reject_jellyfin_local_url(url)
        return original_client_request(self, method, url, *args, **kwargs)

    def guarded_client_send(self, request, *args, **kwargs):
        reject_jellyfin_local_url(request.url)
        return original_client_send(self, request, *args, **kwargs)

    async def guarded_async_request(self, method, url, *args, **kwargs):
        reject_jellyfin_local_url(url)
        return await original_async_request(self, method, url, *args, **kwargs)

    async def guarded_async_send(self, request, *args, **kwargs):
        reject_jellyfin_local_url(request.url)
        return await original_async_send(self, request, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "request", guarded_client_request)
    monkeypatch.setattr(httpx.Client, "send", guarded_client_send)
    monkeypatch.setattr(httpx.AsyncClient, "request", guarded_async_request)
    monkeypatch.setattr(httpx.AsyncClient, "send", guarded_async_send)


def install_jellyfin_stub(monkeypatch) -> None:
    reset_jellyfin_stub_calls()
    for target in _JELLYFIN_CLIENT_PATCH_TARGETS:
        monkeypatch.setattr(target, StubJellyfinClient)
    monkeypatch.setattr("mediatracker.core.attach_deferred.schedule_attach_known_files", lambda *_a, **_k: None)
    block_jellyfin_local_http(monkeypatch)
