from __future__ import annotations

from typing import Mapping, Optional, Union

import httpx

from ._base import DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT, AsyncAPIClient, SyncAPIClient
from .resources.audio import AsyncAudio, Audio
from .resources.chat import AsyncChat, Chat
from .resources.edits import AsyncEdits, Edits
from .resources.generations import AsyncGenerations, Generations
from .resources.simple import (
    Accounts,
    AsyncAccounts,
    AsyncCharacters,
    AsyncModels,
    AsyncStatuses,
    AsyncUploads,
    AsyncUsages,
    Characters,
    Models,
    Statuses,
    Uploads,
    Usages,
)

__all__ = ["AsyncTikiAPI", "TikiAPI"]


class TikiAPI:
    """The TikiAPI client.

    ``api_key`` falls back to the ``TIKIAPI_API_KEY`` environment variable. ``models.list()`` and
    ``status.get()`` also work without a key. Calls that only read are retried ``max_retries`` times on
    429, 5xx and dropped connections; orders and edits are retried safely under an idempotency key.
    """

    models: Models
    generations: Generations
    uploads: Uploads
    chat: Chat
    audio: Audio
    characters: Characters
    edits: Edits
    account: Accounts
    usage: Usages
    status: Statuses

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout, None] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._client = SyncAPIClient(api_key, base_url, timeout, max_retries, default_headers, http_client)
        self.models = Models(self._client)
        self.generations = Generations(self._client)
        self.uploads = Uploads(self._client)
        self.chat = Chat(self._client)
        self.audio = Audio(self._client)
        self.characters = Characters(self._client)
        self.edits = Edits(self._client)
        self.account = Accounts(self._client)
        self.usage = Usages(self._client)
        self.status = Statuses(self._client)

    @property
    def api_key(self) -> Optional[str]:
        return self._client.api_key

    @property
    def base_url(self) -> str:
        return self._client.base_url

    def close(self) -> None:
        """Closes the connections (not a ``http_client`` you passed in)."""
        self._client.close()

    def __enter__(self) -> TikiAPI:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"TikiAPI(base_url={self.base_url!r})"


class AsyncTikiAPI:
    """The TikiAPI client for ``asyncio``: the same resources and methods as :class:`TikiAPI`, awaited."""

    models: AsyncModels
    generations: AsyncGenerations
    uploads: AsyncUploads
    chat: AsyncChat
    audio: AsyncAudio
    characters: AsyncCharacters
    edits: AsyncEdits
    account: AsyncAccounts
    usage: AsyncUsages
    status: AsyncStatuses

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout, None] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._client = AsyncAPIClient(api_key, base_url, timeout, max_retries, default_headers, http_client)
        self.models = AsyncModels(self._client)
        self.generations = AsyncGenerations(self._client)
        self.uploads = AsyncUploads(self._client)
        self.chat = AsyncChat(self._client)
        self.audio = AsyncAudio(self._client)
        self.characters = AsyncCharacters(self._client)
        self.edits = AsyncEdits(self._client)
        self.account = AsyncAccounts(self._client)
        self.usage = AsyncUsages(self._client)
        self.status = AsyncStatuses(self._client)

    @property
    def api_key(self) -> Optional[str]:
        return self._client.api_key

    @property
    def base_url(self) -> str:
        return self._client.base_url

    async def close(self) -> None:
        """Closes the connections (not a ``http_client`` you passed in)."""
        await self._client.close()

    async def __aenter__(self) -> AsyncTikiAPI:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()

    def __repr__(self) -> str:
        return f"AsyncTikiAPI(base_url={self.base_url!r})"
