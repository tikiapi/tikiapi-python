from __future__ import annotations

from typing import TYPE_CHECKING, Any, Awaitable, Callable, Mapping, Optional, Sequence, Union, cast

from .._base import merge_body, new_idempotency_key
from .._utils import async_wait_for, prefer_wait, wait_for, wait_timeout
from ..types import BatchResult, Estimate, Generation, GenerationList
from ._resource import AsyncResource, SyncResource, path_id

if TYPE_CHECKING:
    from typing_extensions import Unpack

    from ..types import EstimateParams, GenerationCreateParams

__all__ = ["AsyncGenerations", "Generations"]

DEFAULT_POLL_INTERVAL = 5.0
DEFAULT_WAIT_TIMEOUT = 1800.0


def _batch_body(
    orders: Sequence[Mapping[str, Any]],
    queue: Optional[bool],
    webhook_url: Optional[str],
    extra_body: Optional[Mapping[str, Any]],
) -> dict[str, Any]:
    return merge_body({"orders": [dict(o) for o in orders], "queue": queue, "webhook_url": webhook_url}, extra_body)


class Generations(SyncResource):
    """Videos, images, music and sound effects: ``/v1/generations``."""

    def create(
        self,
        *,
        idempotency_key: Optional[str] = None,
        wait: Optional[int] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[GenerationCreateParams],
    ) -> Generation:
        """Places an order and answers at once with its id (``status`` "queued" or "running").

        The price is held and taken only when the result is ready. ``wait`` (seconds, 60 at most) holds the
        answer until the result is ready. An idempotency key is made for you, so a dropped connection is retried
        without placing the order twice; pass your own to make repeating the whole call safe too.
        """
        headers = {"Idempotency-Key": idempotency_key or new_idempotency_key()}
        headers.update(prefer_wait(wait) or {})
        return cast(
            Generation,
            self._client.json(
                "POST",
                "/v1/generations",
                json=merge_body(params, extra_body),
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
        on_progress: Optional[Callable[[Generation], Any]] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[GenerationCreateParams],
    ) -> Generation:
        """Places an order and polls it until it is ``succeeded``.

        Raises :class:`~tikiapi.JobFailedError` when it ends ``failed`` or ``canceled`` (nothing is charged
        then) and :class:`~tikiapi.WaitTimeoutError` after ``timeout`` seconds (the order keeps running).
        ``on_progress`` is called with the order each time it is read.
        """
        generation = self.create(idempotency_key=idempotency_key, extra_body=extra_body, **params)
        return wait_for(generation, self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress)

    def wait(
        self,
        generation_id: str,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Generation], Any]] = None,
    ) -> Generation:
        """Polls an order placed earlier until it is ``succeeded`` (raises like ``create_and_wait``)."""
        return wait_for(
            self.get(generation_id), self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress
        )

    def estimate(self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[EstimateParams]) -> Estimate:
        """The price of an order before placing it. Nothing is made or charged."""
        return cast(
            Estimate,
            self._client.json("POST", "/v1/generations/estimate", json=merge_body(params, extra_body), retry=True),
        )

    def batch(
        self,
        orders: Sequence[Union[GenerationCreateParams, Mapping[str, Any]]],
        *,
        queue: Optional[bool] = None,
        webhook_url: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
    ) -> BatchResult:
        """Up to 100 orders in one call: one answer per order, in the order sent (``ok`` true or false)."""
        return cast(
            BatchResult,
            self._client.json(
                "POST",
                "/v1/generations/batch",
                json=_batch_body(orders, queue, webhook_url, extra_body),
                headers={"Idempotency-Key": idempotency_key or new_idempotency_key()},
                retry=True,
            ),
        )

    def get(self, generation_id: str) -> Generation:
        """One order and its result."""
        return cast(Generation, self._client.json("GET", f"/v1/generations/{path_id(generation_id)}", retry=True))

    def list(
        self, *, limit: Optional[int] = None, before: Optional[str] = None, end_user: Optional[str] = None
    ) -> GenerationList:
        """Your orders, newest first. Pass ``next`` of a page as ``before`` for the next one."""
        return cast(
            GenerationList,
            self._client.json(
                "GET", "/v1/generations", params={"limit": limit, "before": before, "end_user": end_user}, retry=True
            ),
        )

    def cancel(self, generation_id: str) -> Generation:
        """Cancels an order that is still queued."""
        return cast(Generation, self._client.json("POST", f"/v1/generations/{path_id(generation_id)}/cancel"))


class AsyncGenerations(AsyncResource):
    """Videos, images, music and sound effects: ``/v1/generations``."""

    async def create(
        self,
        *,
        idempotency_key: Optional[str] = None,
        wait: Optional[int] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[GenerationCreateParams],
    ) -> Generation:
        """Places an order and answers at once with its id. See :meth:`Generations.create`."""
        headers = {"Idempotency-Key": idempotency_key or new_idempotency_key()}
        headers.update(prefer_wait(wait) or {})
        return cast(
            Generation,
            await self._client.json(
                "POST",
                "/v1/generations",
                json=merge_body(params, extra_body),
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
        on_progress: Optional[Callable[[Generation], Union[Any, Awaitable[Any]]]] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[GenerationCreateParams],
    ) -> Generation:
        """Places an order and polls it until it is ``succeeded``. ``on_progress`` may be async."""
        generation = await self.create(idempotency_key=idempotency_key, extra_body=extra_body, **params)
        return await async_wait_for(
            generation, self.get, poll_interval=poll_interval, timeout=timeout, on_progress=on_progress
        )

    async def wait(
        self,
        generation_id: str,
        *,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        timeout: Optional[float] = DEFAULT_WAIT_TIMEOUT,
        on_progress: Optional[Callable[[Generation], Union[Any, Awaitable[Any]]]] = None,
    ) -> Generation:
        """Polls an order placed earlier until it is ``succeeded``."""
        return await async_wait_for(
            await self.get(generation_id),
            self.get,
            poll_interval=poll_interval,
            timeout=timeout,
            on_progress=on_progress,
        )

    async def estimate(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[EstimateParams]
    ) -> Estimate:
        """The price of an order before placing it. Nothing is made or charged."""
        return cast(
            Estimate,
            await self._client.json(
                "POST", "/v1/generations/estimate", json=merge_body(params, extra_body), retry=True
            ),
        )

    async def batch(
        self,
        orders: Sequence[Union[GenerationCreateParams, Mapping[str, Any]]],
        *,
        queue: Optional[bool] = None,
        webhook_url: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
    ) -> BatchResult:
        """Up to 100 orders in one call."""
        return cast(
            BatchResult,
            await self._client.json(
                "POST",
                "/v1/generations/batch",
                json=_batch_body(orders, queue, webhook_url, extra_body),
                headers={"Idempotency-Key": idempotency_key or new_idempotency_key()},
                retry=True,
            ),
        )

    async def get(self, generation_id: str) -> Generation:
        """One order and its result."""
        return cast(Generation, await self._client.json("GET", f"/v1/generations/{path_id(generation_id)}", retry=True))

    async def list(
        self, *, limit: Optional[int] = None, before: Optional[str] = None, end_user: Optional[str] = None
    ) -> GenerationList:
        """Your orders, newest first."""
        return cast(
            GenerationList,
            await self._client.json(
                "GET", "/v1/generations", params={"limit": limit, "before": before, "end_user": end_user}, retry=True
            ),
        )

    async def cancel(self, generation_id: str) -> Generation:
        """Cancels an order that is still queued."""
        return cast(Generation, await self._client.json("POST", f"/v1/generations/{path_id(generation_id)}/cancel"))
