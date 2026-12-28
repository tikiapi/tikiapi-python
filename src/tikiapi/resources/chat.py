from __future__ import annotations

from typing import Any, Literal, Mapping, Sequence, Union, cast, overload

from .._base import AsyncStream, Stream, parse_json
from ..types import ChatCompletion, ChatCompletionChunk, ChatMessage
from ._resource import AsyncResource, SyncResource

__all__ = ["AsyncChat", "AsyncCompletions", "Chat", "Completions"]

#: Long answers take a while: chat and audio calls wait this long unless the client's own timeout is longer.
LONG_TIMEOUT = 600.0

Messages = Sequence[Union[ChatMessage, Mapping[str, Any]]]


def long_timeout(client_timeout: Any) -> Any:
    if isinstance(client_timeout, (int, float)):
        return max(float(client_timeout), LONG_TIMEOUT)
    return client_timeout


def _body(model: str, messages: Messages, stream: bool, kwargs: Mapping[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"model": model, "messages": [dict(m) for m in messages], **kwargs}
    if stream:
        body["stream"] = True
    return body


class Completions(SyncResource):
    @overload
    def create(
        self, *, model: str, messages: Messages, stream: Literal[False] = False, **kwargs: Any
    ) -> ChatCompletion: ...

    @overload
    def create(
        self, *, model: str, messages: Messages, stream: Literal[True], **kwargs: Any
    ) -> Stream[ChatCompletionChunk]: ...

    @overload
    def create(
        self, *, model: str, messages: Messages, stream: bool, **kwargs: Any
    ) -> Union[ChatCompletion, Stream[ChatCompletionChunk]]: ...

    def create(
        self, *, model: str, messages: Messages, stream: bool = False, **kwargs: Any
    ) -> Union[ChatCompletion, Stream[ChatCompletionChunk]]:
        """OpenAI's chat completions. Other OpenAI fields (``temperature``, ``max_tokens``, ``tools``,
        ``response_format`` …) go as keyword arguments. ``stream=True`` gives the chunks as they come."""
        response = self._client.request(
            "POST",
            "/v1/chat/completions",
            json=_body(model, messages, stream, kwargs),
            timeout=long_timeout(self._client.timeout),
            stream=stream,
            headers={"Accept": "text/event-stream"} if stream else None,
        )
        if stream:
            return Stream[ChatCompletionChunk](response)
        return cast(ChatCompletion, parse_json(response))


class Chat(SyncResource):
    @property
    def completions(self) -> Completions:
        return Completions(self._client)


class AsyncCompletions(AsyncResource):
    @overload
    async def create(
        self, *, model: str, messages: Messages, stream: Literal[False] = False, **kwargs: Any
    ) -> ChatCompletion: ...

    @overload
    async def create(
        self, *, model: str, messages: Messages, stream: Literal[True], **kwargs: Any
    ) -> AsyncStream[ChatCompletionChunk]: ...

    @overload
    async def create(
        self, *, model: str, messages: Messages, stream: bool, **kwargs: Any
    ) -> Union[ChatCompletion, AsyncStream[ChatCompletionChunk]]: ...

    async def create(
        self, *, model: str, messages: Messages, stream: bool = False, **kwargs: Any
    ) -> Union[ChatCompletion, AsyncStream[ChatCompletionChunk]]:
        """OpenAI's chat completions; ``stream=True`` gives an async iterator of chunks."""
        response = await self._client.request(
            "POST",
            "/v1/chat/completions",
            json=_body(model, messages, stream, kwargs),
            timeout=long_timeout(self._client.timeout),
            stream=stream,
            headers={"Accept": "text/event-stream"} if stream else None,
        )
        if stream:
            return AsyncStream[ChatCompletionChunk](response)
        return cast(ChatCompletion, parse_json(response))


class AsyncChat(AsyncResource):
    @property
    def completions(self) -> AsyncCompletions:
        return AsyncCompletions(self._client)
