from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Literal, Mapping, Optional, Union, cast, overload

from .._base import merge_body, parse_json
from .._utils import read_file
from ..types import FileInput, Speech, Transcription
from ._resource import AsyncResource, SyncResource
from .chat import long_timeout

if TYPE_CHECKING:
    import httpx
    from typing_extensions import Unpack

    from ..types import SpeechCreateParams, TranscriptionParams

__all__ = ["AsyncAudio", "AsyncAudioSpeech", "AsyncAudioTranscriptions", "Audio", "AudioSpeech", "AudioTranscriptions"]

TextFormat = Literal["text", "srt", "vtt"]
JsonFormat = Literal["json", "verbose_json"]


def _transcription_request(
    file: Optional[FileInput],
    url: Optional[str],
    response_format: Optional[str],
    params: Mapping[str, Any],
    extra_body: Optional[Mapping[str, Any]],
) -> Dict[str, Any]:
    """The request: JSON with a ``url``, or multipart/form-data with the file (as OpenAI's clients send it)."""
    if (file is None) == (url is None):
        raise ValueError("Give either file or url.")
    fields = merge_body({**params, "response_format": response_format}, extra_body)
    if file is None:
        return {"json": {**fields, "url": url}}
    name, content = read_file(file, "audio")
    data: Dict[str, Union[str, List[str]]] = {}
    for key, value in fields.items():
        if key == "timestamp_granularities":
            data["timestamp_granularities[]"] = [str(v) for v in value]
        else:
            data[key] = str(value).lower() if isinstance(value, bool) else str(value)
    return {"data": data, "files": {"file": (name, content, "application/octet-stream")}}


def _transcription_result(response: httpx.Response, response_format: Optional[str]) -> Union[Transcription, str]:
    if response_format in ("text", "srt", "vtt"):
        return response.text
    return cast(Transcription, parse_json(response))


class AudioSpeech(SyncResource):
    def create(self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[SpeechCreateParams]) -> Speech:
        """Reads a text aloud; the answer has a link to the MP3 (``url``)."""
        return cast(
            Speech,
            self._client.json(
                "POST",
                "/v1/audio/speech",
                json=merge_body(params, extra_body),
                timeout=long_timeout(self._client.timeout),
            ),
        )

    def create_bytes(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[SpeechCreateParams]
    ) -> bytes:
        """Reads a text aloud and answers with the MP3 itself."""
        response = self._client.request(
            "POST",
            "/v1/audio/speech",
            json=merge_body(params, extra_body),
            headers={"Accept": "audio/mpeg"},
            timeout=long_timeout(self._client.timeout),
        )
        return response.content


class AudioTranscriptions(SyncResource):
    @overload
    def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: TextFormat,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> str: ...

    @overload
    def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: Optional[JsonFormat] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> Transcription: ...

    def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: Union[TextFormat, JsonFormat, None] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> Union[Transcription, str]:
        """Writes down what is said in a recording: a ``file`` (path, bytes or binary file) or a public ``url``.
        ``response_format`` "text", "srt" or "vtt" gives a string; "json" (default) or "verbose_json" a dict."""
        request = _transcription_request(file, url, response_format, params, extra_body)
        response = self._client.request(
            "POST", "/v1/audio/transcriptions", timeout=long_timeout(self._client.timeout), **request
        )
        return _transcription_result(response, response_format)


class Audio(SyncResource):
    @property
    def speech(self) -> AudioSpeech:
        return AudioSpeech(self._client)

    @property
    def transcriptions(self) -> AudioTranscriptions:
        return AudioTranscriptions(self._client)


class AsyncAudioSpeech(AsyncResource):
    async def create(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[SpeechCreateParams]
    ) -> Speech:
        """Reads a text aloud; the answer has a link to the MP3 (``url``)."""
        return cast(
            Speech,
            await self._client.json(
                "POST",
                "/v1/audio/speech",
                json=merge_body(params, extra_body),
                timeout=long_timeout(self._client.timeout),
            ),
        )

    async def create_bytes(
        self, *, extra_body: Optional[Mapping[str, Any]] = None, **params: Unpack[SpeechCreateParams]
    ) -> bytes:
        """Reads a text aloud and answers with the MP3 itself."""
        response = await self._client.request(
            "POST",
            "/v1/audio/speech",
            json=merge_body(params, extra_body),
            headers={"Accept": "audio/mpeg"},
            timeout=long_timeout(self._client.timeout),
        )
        return response.content


class AsyncAudioTranscriptions(AsyncResource):
    @overload
    async def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: TextFormat,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> str: ...

    @overload
    async def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: Optional[JsonFormat] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> Transcription: ...

    async def create(
        self,
        *,
        file: Optional[FileInput] = None,
        url: Optional[str] = None,
        response_format: Union[TextFormat, JsonFormat, None] = None,
        extra_body: Optional[Mapping[str, Any]] = None,
        **params: Unpack[TranscriptionParams],
    ) -> Union[Transcription, str]:
        """Writes down what is said in a recording: a ``file`` or a public ``url``."""
        request = _transcription_request(file, url, response_format, params, extra_body)
        response = await self._client.request(
            "POST", "/v1/audio/transcriptions", timeout=long_timeout(self._client.timeout), **request
        )
        return _transcription_result(response, response_format)


class AsyncAudio(AsyncResource):
    @property
    def speech(self) -> AsyncAudioSpeech:
        return AsyncAudioSpeech(self._client)

    @property
    def transcriptions(self) -> AsyncAudioTranscriptions:
        return AsyncAudioTranscriptions(self._client)
