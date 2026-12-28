from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

if TYPE_CHECKING:
    from .._base import AsyncAPIClient, SyncAPIClient


def path_id(value: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("Give the id as a non-empty string.")
    return quote(value, safe="")


class SyncResource:
    def __init__(self, client: SyncAPIClient) -> None:
        self._client = client


class AsyncResource:
    def __init__(self, client: AsyncAPIClient) -> None:
        self._client = client
