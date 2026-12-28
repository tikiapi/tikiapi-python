"""Request and response shapes of the TikiAPI, as typed dicts.

Responses are plain ``dict`` objects at runtime; these types describe them for editors and type checkers.
The API may add fields at any time, so code should not assume these are the only keys.
"""

from __future__ import annotations

import os
from typing import IO, Any, Dict, List, Literal, Optional, Sequence, Tuple, TypedDict, Union

__all__ = [
    "Account",
    "AccountAtOnce",
    "AccountBalance",
    "AtOnceKind",
    "BatchItem",
    "BatchResult",
    "Character",
    "CharacterCreateParams",
    "CharacterImage",
    "CharacterList",
    "ChatCompletion",
    "ChatCompletionChoice",
    "ChatCompletionChunk",
    "ChatMessage",
    "Deleted",
    "Edit",
    "EditCaptions",
    "EditClip",
    "EditCreateParams",
    "EditList",
    "EditSoundtrack",
    "Enhancement",
    "ErrorInfo",
    "Estimate",
    "EstimateParams",
    "FileInput",
    "Generation",
    "GenerationCreateParams",
    "GenerationList",
    "JobStatus",
    "Model",
    "ModelList",
    "ModelPrice",
    "Output",
    "Speech",
    "SpeechCreateParams",
    "Status",
    "StatusGroup",
    "Transcription",
    "TranscriptionParams",
    "Upload",
    "Usage",
    "UsageRow",
]

#: A file to send: a path, raw bytes, or a file opened in binary mode.
FileInput = Union[str, "os.PathLike[str]", bytes, IO[bytes]]

#: Where an order or an edit stands. ``succeeded``, ``failed`` and ``canceled`` are final.
JobStatus = Literal["queued", "running", "succeeded", "failed", "canceled"]

# ── Shared ─────────────────────────────────────────────────────────────────────────────────────────────


class _ErrorInfoBase(TypedDict):
    code: str
    message: str


class ErrorInfo(_ErrorInfoBase, total=False):
    """Why a job failed (``Generation.error``, ``Edit.error``)."""

    docs_url: str
    retryable: bool
    hint: str


class _OutputBase(TypedDict):
    url: str
    content_type: str
    bytes: int
    preview_url: Optional[str]
    expires_at: Optional[str]


class Output(_OutputBase, total=False):
    """One result file. Download it: links are temporary (``expires_at``, ISO 8601 UTC)."""

    width: int
    height: int
    duration: float


# ── Models ─────────────────────────────────────────────────────────────────────────────────────────────


class _ModelPriceBase(TypedDict):
    resolution: Optional[str]
    unit: str
    usd: str


class ModelPrice(_ModelPriceBase, total=False):
    """One price line. ``unit`` is "second", "item", "minute", "1M tokens" or "1M characters".
    Amounts are US dollars as decimal strings, for example "0.60"."""

    output_usd: str
    with_video_usd: str
    max_usd: str
    promo_until: str
    list_usd: str


class _ModelBase(TypedDict):
    id: str
    object: Literal["model"]
    name: str
    kind: Literal["video", "image", "text", "audio"]
    description: Optional[str]
    sunset_at: Optional[str]
    capabilities: Dict[str, Any]
    pricing: List[ModelPrice]


class Model(_ModelBase, total=False):
    successor: str
    status: str
    also_sold_as: List[str]
    max_output_tokens: int
    audio: Dict[str, Any]


class ModelList(TypedDict):
    object: Literal["list"]
    data: List[Model]


# ── Generations ────────────────────────────────────────────────────────────────────────────────────────


class _EnhancementBase(TypedDict):
    compression: float
    details: float
    preblur: float
    blur: float
    noise: float
    halo: float


class Enhancement(_EnhancementBase, total=False):
    grain: Optional[Dict[str, float]]


class _ModelField(TypedDict):
    model: str
    """A model id from ``client.models.list()``."""


class _OrderFields(TypedDict, total=False):
    prompt: str
    aspect_ratio: str
    resolution: str
    duration: int
    images: List[str]
    videos: List[str]
    audios: List[str]
    image_mode: Literal["reference", "first_frame", "first_last_frame"]
    audio: bool
    lyrics: str
    style: str
    instrumental: bool
    fast: bool
    upscale_model: str
    fps: int
    enhancement: Enhancement
    audio_mode: Literal["parallel", "sequential"]
    speaker_boxes: List[Tuple[int, int, int, int]]
    character_id: str
    character_ids: List[str]
    end_user: str
    metadata: Dict[str, str]
    queue: bool


class EstimateParams(_ModelField, _OrderFields, total=False):
    """The body of ``POST /v1/generations/estimate``: an order's fields; the prompt may be left out."""


class GenerationCreateParams(_ModelField, _OrderFields, total=False):
    """The body of ``POST /v1/generations``. Reference files are https links or upload ids."""

    webhook_url: str


class _GenerationBase(TypedDict):
    id: str
    object: Literal["generation"]
    model: str
    status: JobStatus
    mode: Literal["live", "test"]
    price: str
    charged: str
    input: Dict[str, Any]
    outputs: List[Output]
    error: Optional[ErrorInfo]
    end_user: Optional[str]
    metadata: Dict[str, str]
    created_at: str
    finished_at: Optional[str]


class Generation(_GenerationBase, total=False):
    """An order: a video, an image, a song or a sound effect. ``charged`` is "0.00" unless it succeeded."""

    in_queue: bool
    eta_seconds: Optional[int]
    taking_longer: Optional[bool]
    max_wait_seconds: Optional[int]


class GenerationList(TypedDict):
    object: Literal["list"]
    data: List[Generation]
    next: Optional[str]
    """Pass it as ``before`` for the next page; ``None`` on the last one."""


class _EstimateBase(TypedDict):
    object: Literal["estimate"]
    model: str
    price: str
    can_order_now: bool


class Estimate(_EstimateBase, total=False):
    """An order's price before it is placed. ``charge`` is what this key would pay (a test key pays nothing)."""

    kind: str
    mode: Literal["live", "test"]
    charge: str
    available_balance: str
    enough_balance: bool
    max_prompt_characters: int
    public_price: str
    max_price: str
    price_note: str
    list_price: str
    promo_until: str
    note: str
    also_sold_as: List[str]
    input: Dict[str, Any]


class _BatchItemBase(TypedDict):
    index: int
    ok: bool


class BatchItem(_BatchItemBase, total=False):
    generation: Generation
    error: Dict[str, Any]


class BatchResult(TypedDict):
    object: Literal["list"]
    placed: int
    refused: int
    data: List[BatchItem]


# ── Uploads ────────────────────────────────────────────────────────────────────────────────────────────


class _UploadBase(TypedDict):
    id: str
    url: str


class Upload(_UploadBase, total=False):
    """A stored file. Use ``id`` or ``url`` in ``images``, ``videos`` or ``audios``; it lasts 48 hours."""

    kind: Literal["image", "video", "audio"]
    content_type: str
    bytes: int
    duration: float
    expires_at: str


# ── Chat ───────────────────────────────────────────────────────────────────────────────────────────────


class _ChatMessageBase(TypedDict):
    role: str


class ChatMessage(_ChatMessageBase, total=False):
    """An OpenAI chat message. ``content`` may be a string or a list of parts."""

    content: Union[str, List[Dict[str, Any]], None]
    name: str
    tool_calls: List[Dict[str, Any]]
    tool_call_id: str


class ChatCompletionChoice(TypedDict, total=False):
    index: int
    message: ChatMessage
    finish_reason: Optional[str]


class ChatCompletion(TypedDict, total=False):
    """OpenAI's chat completion object."""

    id: str
    object: str
    created: int
    model: str
    choices: List[ChatCompletionChoice]
    usage: Dict[str, Any]


class ChatCompletionChunk(TypedDict, total=False):
    """One chunk of a streamed chat completion (OpenAI's ``chat.completion.chunk``)."""

    id: str
    object: str
    created: int
    model: str
    choices: List[Dict[str, Any]]
    usage: Optional[Dict[str, Any]]


# ── Audio ──────────────────────────────────────────────────────────────────────────────────────────────


class _SpeechRequired(TypedDict):
    model: str
    input: str


class SpeechCreateParams(_SpeechRequired, total=False):
    voice: str
    instructions: str
    response_format: Literal["mp3"]
    speed: float
    stream_format: Literal["audio"]
    reference_audio_url: str
    reference_text: str
    user: str


class _SpeechBase(TypedDict):
    id: str
    object: Literal["audio.speech"]
    model: str
    status: str
    url: Optional[str]
    duration: Optional[float]
    characters: int
    price: str
    charged: str


class Speech(_SpeechBase, total=False):
    content_type: str


class TranscriptionParams(_ModelField, total=False):
    language: str
    prompt: str
    temperature: float
    timestamp_granularities: List[Literal["word", "segment"]]
    user: str


class Transcription(TypedDict, total=False):
    """OpenAI's transcription object (``json`` or ``verbose_json``)."""

    text: str
    task: str
    language: str
    duration: float
    segments: List[Dict[str, Any]]
    words: List[Dict[str, Any]]
    usage: Dict[str, Any]


# ── Characters ─────────────────────────────────────────────────────────────────────────────────────────


class _CharacterRequired(TypedDict):
    name: str
    face_image: str


class CharacterCreateParams(_CharacterRequired, total=False):
    """Images are https links or upload ids."""

    body_image: str
    extra_images: List[str]
    notes: str


class CharacterImage(TypedDict, total=False):
    url: str
    content_type: str
    bytes: int


class _CharacterBase(TypedDict):
    id: str
    name: str


class Character(_CharacterBase, total=False):
    object: Literal["character"]
    notes: Optional[str]
    face_image: Optional[CharacterImage]
    body_image: Optional[CharacterImage]
    extra_images: List[CharacterImage]
    created_at: str


class CharacterList(TypedDict):
    object: Literal["list"]
    data: List[Character]


class Deleted(TypedDict, total=False):
    id: str
    object: str
    deleted: bool


# ── Edits ──────────────────────────────────────────────────────────────────────────────────────────────


class _EditClipBase(TypedDict):
    url: str


class EditClip(_EditClipBase, total=False):
    start: float
    end: float


class _EditSoundtrackBase(TypedDict):
    url: str


class EditSoundtrack(_EditSoundtrackBase, total=False):
    volume: float
    start: float


class EditCaptions(TypedDict, total=False):
    text: str
    words: List[Dict[str, Any]]
    segments: List[Dict[str, Any]]
    style: Dict[str, Any]


class _EditOperation(TypedDict):
    operation: Literal["reframe", "assemble"]


class EditCreateParams(_EditOperation, total=False):
    """``reframe`` takes ``input`` and ``aspect_ratio`` (plus ``mode``, ``focus``, ``resolution``, ``start``,
    ``end``); ``assemble`` takes ``clips`` (plus ``audio``, ``clip_volume``, ``captions``, ``size``, ``fit``)."""

    input: str
    aspect_ratio: Literal["9:16", "16:9", "1:1"]
    mode: Literal["crop", "blur"]
    focus: Dict[str, float]
    resolution: Literal["720p", "1080p"]
    start: float
    end: float
    clips: Sequence[EditClip]
    audio: EditSoundtrack
    clip_volume: float
    captions: EditCaptions
    size: Literal["1080x1920", "source"]
    fit: Literal["crop", "blur"]


class _EditBase(TypedDict):
    id: str
    status: JobStatus


class Edit(_EditBase, total=False):
    object: Literal["edit"]
    operation: Literal["reframe", "assemble"]
    mode: Literal["live", "test"]
    price_per_second: str
    max_price: str
    price: Optional[str]
    charged: str
    duration: Optional[float]
    input: Dict[str, Any]
    outputs: List[Output]
    error: Optional[ErrorInfo]
    created_at: str
    finished_at: Optional[str]


class _EditListBase(TypedDict):
    object: Literal["list"]
    data: List[Edit]


class EditList(_EditListBase, total=False):
    next: Optional[str]


# ── Account ────────────────────────────────────────────────────────────────────────────────────────────


class AccountBalance(TypedDict):
    currency: Literal["USD"]
    total: str
    held: str
    available: str


class AtOnceKind(TypedDict):
    limit: int
    running: int
    free: int


class AccountAtOnce(TypedDict):
    video: AtOnceKind
    image: AtOnceKind
    audio: AtOnceKind
    text: AtOnceKind
    key_limit: Optional[int]


class Account(TypedDict):
    object: Literal["account"]
    id: str
    name: str
    key_mode: Literal["live", "test"]
    balance: AccountBalance
    at_once: AccountAtOnce
    top_up_url: str


class _UsageRowBase(TypedDict):
    requests: int
    succeeded: int
    failed: int
    charged: str


class UsageRow(_UsageRowBase, total=False):
    day: str
    model: str
    key_id: Optional[str]
    key_name: Optional[str]
    end_user: Optional[str]


# "from" is a Python keyword, hence the functional form.
_UsageBase = TypedDict("_UsageBase", {"object": Literal["usage"], "from": str, "to": str, "group_by": List[str]})


class Usage(_UsageBase, total=False):
    data: List[UsageRow]
    total_charged: str
    truncated: bool


class StatusGroup(TypedDict):
    id: str
    name: str
    state: str
    models: int


class Status(TypedDict, total=False):
    object: Literal["status"]
    window_minutes: int
    updated_at: str
    groups: List[StatusGroup]
