from __future__ import annotations

from typing import TYPE_CHECKING, Any, Awaitable, Callable, Mapping, Optional, Union, cast

from .._base import merge_body, new_idempotency_key
from .._utils import async_wait_for, prefer_wait, wait_for, wait_timeout
from ..types import Edit, EditList
from ._resource import AsyncResource, SyncResource, path_id

if TYPE_CHECKING:
    from typing_extensions import Unpack

    from ..types import EditCreateParams

__all__ = ["AsyncEdits", "Edits"]

DEFAULT_POLL_INTERVAL = 3.0
DEFAULT_WAIT_TIMEOUT = 900.0


def _body(params: Mapping[str, Any], extra_body: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    body = merge_body(params, extra_body)
    if "clips" in body:
        body["clips"] = [dict(clip) for clip in body["clips"]]
    return body


class Edits(SyncResource):
    """Cut, join, reframe or caption your clips: ``/v1/edits``."""

    def create(
        self,
        *,
        idempotency_key: Optional[str] = None,
        wait: Optional[int] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[EditCreateParams],
    ) -> Edit:
        """Starts an edit: ``operation="reframe"`` (``input``, ``aspect_ratio``) or ``operation="assemble"``
        (``clips``). An idempotency key is made for you so a retried call never runs twice."""
        headers = {"Idempotency-Key": idempotency_key or new_idempotency_key()}
        headers.update(prefer_wait(wait) or {})
        return cast(
            Edit,
            self._client.json(
                "POST",
                "/v1/edits",
                json=_body(params, extra_body),
                headers=headers,
                timeout=wait_timeout(self._client.timeout, wait),
                retry=True,
            ),
        )

    def create_and_wait(
        self,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Edit], Any]] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[EditCreateParams],
    ) -> Edit:
        """Starts an edit and polls it until it is ``succeeded``; raises like
        :meth:`Generations.create_and_wait`."""
        edit = self.create(idempotency_key=idempotency_key, extra_body=extra_body, **params)
        return wait_for(edit, self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress)

    #: The same as :meth:`create_and_wait`.
    edit_and_wait = create_and_wait

    def wait(
        self,
        edit_id: str,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Edit], Any]] = None,
    ) -> Edit:
        """Polls an edit started earlier until it is ``succeeded``."""
        return wait_for(
            self.get(edit_id), self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress
        )

    def get(self, edit_id: str) -> Edit:
        return cast(Edit, self._client.json("GET", f"/v1/edits/{path_id(edit_id)}", retry=True))

    def list(self, *, limit: Optional[int] = None, before: Optional[str] = None) -> EditList:
        """Your edits, newest first."""
        return cast(
            EditList, self._client.json("GET", "/v1/edits", params={"limit": limit, "before": before}, retry=True)
        )

    def cancel(self, edit_id: str) -> Edit:
        """Cancels an edit that is still queued."""
        return cast(Edit, self._client.json("POST", f"/v1/edits/{path_id(edit_id)}/cancel"))


class AsyncEdits(AsyncResource):
    """Cut, join, reframe or caption your clips: ``/v1/edits``."""

    async def create(
        self,
        *,
        idempotency_key: Optional[str] = None,
        wait: Optional[int] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[EditCreateParams],
    ) -> Edit:
        """Starts an edit. See :meth:`Edits.create`."""
        headers = {"Idempotency-Key": idempotency_key or new_idempotency_key()}
        headers.update(prefer_wait(wait) or {})
        return cast(
            Edit,
            await self._client.json(
                "POST",
                "/v1/edits",
                json=_body(params, extra_body),
                headers=headers,
                timeout=wait_timeout(self._client.timeout, wait),
                retry=True,
            ),
        )

    async def create_and_wait(
        self,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Edit], Union[Any, Awaitable[Any]]]] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[EditCreateParams],
    ) -> Edit:
        """Starts an edit and polls it until it is ``succeeded``. ``on_progress`` may be async."""
        edit = await self.create(idempotency_key=idempotency_key, extra_body=extra_body, **params)
        return await async_wait_for(
            edit, self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress
        )

    #: The same as :meth:`create_and_wait`.
    edit_and_wait = create_and_wait

    async def wait(
        self,
        edit_id: str,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Edit], Union[Any, Awaitable[Any]]]] = None,
    ) -> Edit:
        """Polls an edit started earlier until it is ``succeeded``."""
        return await async_wait_for(
            await self.get(edit_id), self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress
        )

    async def get(self, edit_id: str) -> Edit:
        return cast(Edit, await self._client.json("GET", f"/v1/edits/{path_id(edit_id)}", retry=True))

    async def list(self, *, limit: Optional[int] = None, before: Optional[str] = None) -> EditList:
        """Your edits, newest first."""
        return cast(
            EditList, await self._client.json("GET", "/v1/edits", params={"limit": limit, "before": before}, retry=True)
        )

    async def cancel(self, edit_id: str) -> Edit:
        """Cancels an edit that is still queued."""
        return cast(Edit, await self._client.json("POST", f"/v1/edits/{path_id(edit_id)}/cancel"))
