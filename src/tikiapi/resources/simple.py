"""Models, uploads, characters, account, usage and status."""

from __future__ import annotations

import datetime as _dt
from typing import TYPE_CHECKING, Any, Mapping, Optional, Sequence, Union, cast

from .._base import merge_body
from .._utils import read_file
from ..types import Account, Character, CharacterList, Deleted, FileInput, ModelList, Status, Upload, Usage
from ._resource import AsyncResource, SyncResource, path_id

if TYPE_CHECKING:
    from typing_extensions import Unpack

    from ..types import CharacterCreateParams

__all__ = [
    "Accounts",
    "AsyncAccounts",
    "AsyncCharacters",
    "AsyncModels",
    "AsyncStatuses",
    "AsyncUploads",
    "AsyncUsages",
    "Characters",
    "Models",
    "Statuses",
    "Uploads",
    "Usages",
]

DateLike = Union[str, _dt.date]


def _day(value: Optional[DateLike]) -> Optional[str]:
    if value is None or isinstance(value, str):
        return value
    return value.isoformat()[:10]


def _usage_params(
    from_: Optional[DateLike],
    to: Optional[DateLike],
    group_by: Union[str, Sequence[str], None],
    end_user: Optional[str],
    key_id: Optional[str],
    model: Optional[str],
) -> dict[str, Optional[str]]:
    groups = group_by if group_by is None or isinstance(group_by, str) else ",".join(group_by)
    return {
        "from": _day(from_),
        "to": _day(to),
        "group_by": groups,
        "end_user": end_user,
        "key_id": key_id,
        "model": model,
    }


_OCTET = {"Content-Type": "application/octet-stream"}


# ── Sync ───────────────────────────────────────────────────────────────────────────────────────────────


class Models(SyncResource):
    def list(self) -> ModelList:
        """Every model with its limits (``capabilities``) and live prices. Works without a key; with one the
        prices are your own. Ids and prices change, so read them here rather than hardcoding them."""
        return cast(ModelList, self._client.json("GET", "/v1/models", retry=True))


class Uploads(SyncResource):
    def create(self, file: FileInput) -> Upload:
        """Uploads your own image, video or audio (a path, bytes or a binary file object). Use the answer's
        ``id`` or ``url`` in an order's ``images``, ``videos`` or ``audios``; it lasts 48 hours."""
        _, content = read_file(file)
        return cast(Upload, self._client.json("POST", "/v1/uploads", content=content, headers=_OCTET))


class Characters(SyncResource):
    def create(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[CharacterCreateParams]
    ) -> Character:
        """Saves a person to keep the same in every order (``character_id``)."""
        return cast(Character, self._client.json("POST", "/v1/characters", json=merge_body(params, extra_body)))

    def list(self) -> CharacterList:
        return cast(CharacterList, self._client.json("GET", "/v1/characters", retry=True))

    def get(self, character_id: str) -> Character:
        return cast(Character, self._client.json("GET", f"/v1/characters/{path_id(character_id)}", retry=True))

    def delete(self, character_id: str) -> Deleted:
        return cast(Deleted, self._client.json("DELETE", f"/v1/characters/{path_id(character_id)}"))


class Accounts(SyncResource):
    def get(self) -> Account:
        """Your balance and how many orders of each kind may run at once."""
        return cast(Account, self._client.json("GET", "/v1/account", retry=True))


class Usages(SyncResource):
    def get(
        self,
        *,
        from_: Optional[DateLike] = None,
        to: Optional[DateLike] = None,
        group_by: Union[str, Sequence[str], None] = None,
        end_user: Optional[str] = None,
        key_id: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Usage:
        """What your live keys ran and paid for. ``from_``/``to`` are days (``YYYY-MM-DD`` or ``date``);
        ``group_by`` takes "day", "model", "key", "end_user"."""
        params = _usage_params(from_, to, group_by, end_user, key_id, model)
        return cast(Usage, self._client.json("GET", "/v1/usage", params=params, retry=True))


class Statuses(SyncResource):
    def get(self) -> Status:
        """Whether each group of models works right now. Works without a key."""
        return cast(Status, self._client.json("GET", "/v1/status", retry=True))


# ── Async ──────────────────────────────────────────────────────────────────────────────────────────────


class AsyncModels(AsyncResource):
    async def list(self) -> ModelList:
        """Every model with its limits and live prices."""
        return cast(ModelList, await self._client.json("GET", "/v1/models", retry=True))


class AsyncUploads(AsyncResource):
    async def create(self, file: FileInput) -> Upload:
        """Uploads your own image, video or audio; it lasts 48 hours."""
        _, content = read_file(file)
        return cast(Upload, await self._client.json("POST", "/v1/uploads", content=content, headers=_OCTET))


class AsyncCharacters(AsyncResource):
    async def create(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[CharacterCreateParams]
    ) -> Character:
        """Saves a person to keep the same in every order (``character_id``)."""
        return cast(Character, await self._client.json("POST", "/v1/characters", json=merge_body(params, extra_body)))

    async def list(self) -> CharacterList:
        return cast(CharacterList, await self._client.json("GET", "/v1/characters", retry=True))

    async def get(self, character_id: str) -> Character:
        return cast(Character, await self._client.json("GET", f"/v1/characters/{path_id(character_id)}", retry=True))

    async def delete(self, character_id: str) -> Deleted:
        return cast(Deleted, await self._client.json("DELETE", f"/v1/characters/{path_id(character_id)}"))


class AsyncAccounts(AsyncResource):
    async def get(self) -> Account:
        """Your balance and how many orders of each kind may run at once."""
        return cast(Account, await self._client.json("GET", "/v1/account", retry=True))


class AsyncUsages(AsyncResource):
    async def get(
        self,
        *,
        from_: Optional[DateLike] = None,
        to: Optional[DateLike] = None,
        group_by: Union[str, Sequence[str], None] = None,
        end_user: Optional[str] = None,
        key_id: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Usage:
        """What your live keys ran and paid for."""
        params = _usage_params(from_, to, group_by, end_user, key_id, model)
        return cast(Usage, await self._client.json("GET", "/v1/usage", params=params, retry=True))


class AsyncStatuses(AsyncResource):
    async def get(self) -> Status:
        """Whether each group of models works right now."""
        return cast(Status, await self._client.json("GET", "/v1/status", retry=True))
