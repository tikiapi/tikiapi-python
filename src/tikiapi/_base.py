from __future__ import annotations

import asyncio
import email.utils
import json
import os
import random
import time
import uuid
from typing import Any, AsyncIterator, Dict, Generic, Iterator, Mapping, Optional, TypeVar, Union

import httpx

from ._errors import TikiAPIError
from ._version import __version__

DEFAULT_BASE_URL = "https://api.tikiapi.com"
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_RETRIES = 2
MAX_RETRY_DELAY = 60.0

# Module-level so tests can make retries instant.
_sleep = time.sleep
_async_sleep = asyncio.sleep

Params = Mapping[str, Union[str, int, float, bool, None]]
T = TypeVar("T")


def new_idempotency_key() -> str:
    return f"tikiapi-python-{uuid.uuid4().hex}"


def drop_none(values: Mapping[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in values.items() if v is not None}


def merge_body(params: Mapping[str, Any], extra_body: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    body = drop_none(params)
    if extra_body:
        body.update(extra_body)
    return body


def _retry_after(response: Optional[httpx.Response]) -> Optional[float]:
    if response is None:
        return None
    value = response.headers.get("retry-after")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return max(0.0, when.timestamp() - time.time())


def retry_delay(attempt: int, response: Optional[httpx.Response]) -> float:
    """Retry-After when the API sends it, otherwise exponential backoff with jitter: ~0.5 s, 1 s, 2 s … 8 s."""
    after = _retry_after(response)
    if after is not None:
        return min(after, MAX_RETRY_DELAY)
    base: float = min(8.0, 0.5 * (2**attempt))
    return base * (0.75 + random.random() * 0.5)


def should_retry(response: httpx.Response) -> bool:
    if response.status_code != 429 and response.status_code < 500:
        return False
    # The API says when the same request can't work later; trust it.
    try:
        body = response.json()
    except ValueError:
        return True
    info = body.get("error") if isinstance(body, dict) else None
    return not (isinstance(info, dict) and info.get("retryable") is False)


def connection_error(err: Exception) -> TikiAPIError:
    kind = "timed out" if isinstance(err, httpx.TimeoutException) else "failed"
    return TikiAPIError(f"The connection to the API {kind}: {err}", code="connection_error", retryable=True)


def parse_json(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError as err:
        raise TikiAPIError(
            "The API answered with something that isn't JSON.",
            status=response.status_code,
            code="invalid_response",
            request_id=response.headers.get("x-request-id"),
            body=response.text[:2000],
        ) from err


def _sse_data(lines: Iterator[str]) -> Iterator[str]:
    """The ``data`` of each server-sent event, until ``[DONE]``."""
    data: list[str] = []
    for line in lines:
        if line == "":
            if data:
                payload = "\n".join(data)
                data = []
                if payload.strip() == "[DONE]":
                    return
                yield payload
            continue
        if line.startswith(":"):
            continue
        field, _, value = line.partition(":")
        if field == "data":
            data.append(value[1:] if value.startswith(" ") else value)
    if data:
        payload = "\n".join(data)
        if payload.strip() != "[DONE]":
            yield payload


def _decode_event(payload: str) -> Any:
    event = json.loads(payload)
    if isinstance(event, dict) and isinstance(event.get("error"), dict):
        info = event["error"]
        raise TikiAPIError(
            str(info.get("message") or "The stream failed."),
            code=str(info.get("code") or "stream_error"),
            request_id=info.get("request_id"),
            body=event,
        )
    return event


class Stream(Generic[T]):
    """Chunks of a streamed answer. Iterate over it; it closes itself at the end, or call ``close()``."""

    def __init__(self, response: httpx.Response) -> None:
        self.response = response
        self._events = (_decode_event(p) for p in _sse_data(response.iter_lines()))

    def __iter__(self) -> Iterator[T]:
        try:
            yield from self._events
        finally:
            self.close()

    def __enter__(self) -> Stream[T]:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self.response.close()


class AsyncStream(Generic[T]):
    """Chunks of a streamed answer. ``async for`` over it; it closes itself at the end, or call ``aclose()``."""

    def __init__(self, response: httpx.Response) -> None:
        self.response = response

    async def __aiter__(self) -> AsyncIterator[T]:
        try:
            data: list[str] = []
            async for line in self.response.aiter_lines():
                # Same parsing as the sync stream, fed one line at a time.
                if line == "":
                    if data:
                        payload = "\n".join(data)
                        data = []
                        if payload.strip() == "[DONE]":
                            return
                        yield _decode_event(payload)
                    continue
                if line.startswith(":"):
                    continue
                field, _, value = line.partition(":")
                if field == "data":
                    data.append(value[1:] if value.startswith(" ") else value)
            if data and "\n".join(data).strip() != "[DONE]":
                yield _decode_event("\n".join(data))
        finally:
            await self.aclose()

    async def __aenter__(self) -> AsyncStream[T]:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self.response.aclose()


class _BaseClient:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
        default_headers: Optional[Mapping[str, str]],
    ) -> None:
        self.api_key = api_key if api_key is not None else os.environ.get("TIKIAPI_API_KEY") or None
        self.base_url = (base_url or os.environ.get("TIKIAPI_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self._default_headers = dict(default_headers or {})

    def _headers(self, extra: Optional[Mapping[str, str]]) -> Dict[str, str]:
        headers = {"User-Agent": f"tikiapi-python/{__version__}", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        headers.update(self._default_headers)
        if extra:
            headers.update(extra)
        return headers

    def _build(
        self,
        client: Union[httpx.Client, httpx.AsyncClient],
        method: str,
        path: str,
        *,
        json_body: Any,
        params: Optional[Params],
        content: Any,
        files: Any,
        data: Any,
        headers: Optional[Mapping[str, str]],
        timeout: Union[float, httpx.Timeout, None],
    ) -> httpx.Request:
        kwargs: Dict[str, Any] = {}
        if json_body is not None:
            kwargs["json"] = json_body
        if content is not None:
            kwargs["content"] = content
        if files is not None:
            kwargs["files"] = files
        if data is not None:
            kwargs["data"] = data
        if params:
            kwargs["params"] = drop_none(params)
        return client.build_request(
            method,
            self.base_url + path,
            headers=self._headers(headers),
            timeout=timeout if timeout is not None else self.timeout,
            **kwargs,
        )


class SyncAPIClient(_BaseClient):
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
        default_headers: Optional[Mapping[str, str]],
        http_client: Optional[httpx.Client],
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries, default_headers)
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[Params] = None,
        content: Any = None,
        files: Any = None,
        data: Any = None,
        headers: Optional[Mapping[str, str]] = None,
        timeout: Union[float, httpx.Timeout, None] = None,
        retry: bool = False,
        stream: bool = False,
    ) -> httpx.Response:
        """Sends a request; retries 429, 5xx and dropped connections when ``retry`` (idempotent calls only)."""
        attempts = 1 + (self.max_retries if retry else 0)
        for attempt in range(attempts):
            last = attempt == attempts - 1
            request = self._build(
                self._client,
                method,
                path,
                json_body=json,
                params=params,
                content=content,
                files=files,
                data=data,
                headers=headers,
                timeout=timeout,
            )
            try:
                response = self._client.send(request, stream=stream)
            except httpx.TransportError as err:
                if last:
                    raise connection_error(err) from err
                _sleep(retry_delay(attempt, None))
                continue
            if response.is_success:
                return response
            if stream:
                response.read()
                response.close()
            if not last and should_retry(response):
                _sleep(retry_delay(attempt, response))
                continue
            raise TikiAPIError.from_response(response)
        raise AssertionError("unreachable")  # pragma: no cover

    def json(self, method: str, path: str, **kwargs: Any) -> Any:
        return parse_json(self.request(method, path, **kwargs))


class AsyncAPIClient(_BaseClient):
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: Union[float, httpx.Timeout, None],
        max_retries: int,
        default_headers: Optional[Mapping[str, str]],
        http_client: Optional[httpx.AsyncClient],
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries, default_headers)
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient()

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[Params] = None,
        content: Any = None,
        files: Any = None,
        data: Any = None,
        headers: Optional[Mapping[str, str]] = None,
        timeout: Union[float, httpx.Timeout, None] = None,
        retry: bool = False,
        stream: bool = False,
    ) -> httpx.Response:
        attempts = 1 + (self.max_retries if retry else 0)
        for attempt in range(attempts):
            last = attempt == attempts - 1
            request = self._build(
                self._client,
                method,
                path,
                json_body=json,
                params=params,
                content=content,
                files=files,
                data=data,
                headers=headers,
                timeout=timeout,
            )
            try:
                response = await self._client.send(request, stream=stream)
            except httpx.TransportError as err:
                if last:
                    raise connection_error(err) from err
                await _async_sleep(retry_delay(attempt, None))
                continue
            if response.is_success:
                return response
            if stream:
                await response.aread()
                await response.aclose()
            if not last and should_retry(response):
                await _async_sleep(retry_delay(attempt, response))
                continue
            raise TikiAPIError.from_response(response)
        raise AssertionError("unreachable")  # pragma: no cover

    async def json(self, method: str, path: str, **kwargs: Any) -> Any:
        return parse_json(await self.request(method, path, **kwargs))
