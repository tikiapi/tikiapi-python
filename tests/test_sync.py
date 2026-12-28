from __future__ import annotations

import datetime as dt
import io
from pathlib import Path
from typing import Any, Dict, List

import httpx
import pytest
import respx

from tikiapi import JobFailedError, TikiAPI, WaitTimeoutError

from .conftest import BASE, KEY, body_of, edit, generation

# ── Models, status, account, usage ─────────────────────────────────────────────────────────────────────


def test_models_list(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/models").respond(json={"object": "list", "data": [{"id": "m1", "kind": "video"}]})
    models = client.models.list()
    assert models["data"][0]["id"] == "m1"
    request = route.calls.last.request
    assert request.headers["Authorization"] == f"Bearer {KEY}"
    assert request.headers["User-Agent"].startswith("tikiapi-python/")


def test_status_get(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/status").respond(json={"object": "status", "groups": [{"id": "video", "state": "ok"}]})
    assert client.status.get()["groups"][0]["state"] == "ok"


def test_account_get(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/account").respond(json={"object": "account", "balance": {"available": "1.00"}})
    assert client.account.get()["balance"]["available"] == "1.00"


def test_usage_get(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/usage").respond(json={"object": "usage", "from": "2026-12-01", "to": "2026-12-28"})
    client.usage.get(from_=dt.date(2026, 12, 1), to="2026-12-28", group_by=["day", "model"], model="m1")
    params = route.calls.last.request.url.params
    assert params["from"] == "2026-12-01"
    assert params["to"] == "2026-12-28"
    assert params["group_by"] == "day,model"
    assert params["model"] == "m1"
    assert "end_user" not in params


# ── Generations ────────────────────────────────────────────────────────────────────────────────────────


def test_generation_create(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/generations").respond(202, json=generation())
    result = client.generations.create(
        model="some-video-model",
        prompt="a cat surfing",
        duration=5,
        aspect_ratio="9:16",
        metadata={"order": "42"},
        extra_body={"new_field": True},
    )
    assert result["id"] == "gen_1"
    request = route.calls.last.request
    assert body_of(request) == {
        "model": "some-video-model",
        "prompt": "a cat surfing",
        "duration": 5,
        "aspect_ratio": "9:16",
        "metadata": {"order": "42"},
        "new_field": True,
    }
    assert request.headers["Idempotency-Key"].startswith("tikiapi-python-")
    assert "Prefer" not in request.headers


def test_generation_create_with_wait_and_own_key(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/generations").respond(200, json=generation("succeeded"))
    client.generations.create(model="m", prompt="p", wait=90, idempotency_key="mine")
    request = route.calls.last.request
    assert request.headers["Prefer"] == "wait=60"
    assert request.headers["Idempotency-Key"] == "mine"


def test_generation_estimate(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/generations/estimate").respond(
        json={"object": "estimate", "model": "m", "price": "0.30", "can_order_now": True}
    )
    assert client.generations.estimate(model="m", duration=5)["price"] == "0.30"
    assert body_of(route.calls.last.request) == {"model": "m", "duration": 5}


def test_generation_batch(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/generations/batch").respond(
        json={"object": "list", "placed": 1, "refused": 0, "data": [{"index": 0, "ok": True}]}
    )
    result = client.generations.batch([{"model": "m", "prompt": "a"}], queue=True)
    assert result["placed"] == 1
    request = route.calls.last.request
    assert body_of(request) == {"orders": [{"model": "m", "prompt": "a"}], "queue": True}
    assert request.headers["Idempotency-Key"]


def test_generation_get_list_cancel(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/generations/gen_1").respond(json=generation("running"))
    listing = api.get("/v1/generations").respond(json={"object": "list", "data": [generation()], "next": "gen_0"})
    api.post("/v1/generations/gen_1/cancel").respond(json=generation("canceled"))
    assert client.generations.get("gen_1")["status"] == "running"
    assert client.generations.list(limit=5, before="gen_9")["next"] == "gen_0"
    assert dict(listing.calls.last.request.url.params) == {"limit": "5", "before": "gen_9"}
    assert client.generations.cancel("gen_1")["status"] == "canceled"


def test_generation_id_is_escaped(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/generations/a%2Fb").respond(json=generation())
    client.generations.get("a/b")
    assert route.called


def test_create_and_wait(client: TikiAPI, api: respx.MockRouter, sleeps: List[float]) -> None:
    api.post("/v1/generations").respond(202, json=generation("queued"))
    api.get("/v1/generations/gen_1").mock(
        side_effect=[
            httpx.Response(200, json=generation("running")),
            httpx.Response(200, json=generation("succeeded")),
        ]
    )
    seen: List[str] = []
    result = client.generations.create_and_wait(
        model="m", prompt="p", poll_interval=2, on_progress=lambda g: seen.append(g["status"])
    )
    assert result["status"] == "succeeded"
    assert result["outputs"][0]["url"].endswith(".mp4")
    assert seen == ["queued", "running", "succeeded"]
    assert sleeps == [2, 2]


def test_create_and_wait_failed(client: TikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/generations").respond(202, json=generation("queued"))
    api.get("/v1/generations/gen_1").respond(json=generation("failed"))
    with pytest.raises(JobFailedError) as caught:
        client.generations.create_and_wait(model="m", prompt="p")
    assert caught.value.code == "generation_failed"
    assert caught.value.job["status"] == "failed"


def test_create_and_wait_timeout(api: respx.MockRouter, monkeypatch: pytest.MonkeyPatch) -> None:
    # Real (short) sleeps here, so the deadline is really reached.
    import time

    from tikiapi import _base

    monkeypatch.setattr(_base, "_sleep", time.sleep)
    api.post("/v1/generations").respond(202, json=generation("queued"))
    polls = api.get("/v1/generations/gen_1").respond(json=generation("running"))
    with TikiAPI(api_key=KEY, base_url=BASE) as client, pytest.raises(WaitTimeoutError) as caught:
        client.generations.create_and_wait(model="m", prompt="p", poll_interval=0.01, timeout=0.05)
    assert caught.value.code == "wait_timeout"
    assert caught.value.job["status"] == "running"
    assert polls.call_count >= 1


def test_wait_for_existing(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/generations/gen_1").respond(json=generation("succeeded"))
    assert client.generations.wait("gen_1")["status"] == "succeeded"


# ── Uploads ────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("kind", ["path", "pathlib", "bytes", "file"])
def test_upload(client: TikiAPI, api: respx.MockRouter, tmp_path: Path, kind: str) -> None:
    route = api.post("/v1/uploads").respond(201, json={"id": "up-1", "url": "https://files.example/up-1"})
    payload = b"\x89PNG fake"
    target = tmp_path / "photo.png"
    target.write_bytes(payload)
    source: Any = {"path": str(target), "pathlib": target, "bytes": payload, "file": io.BytesIO(payload)}[kind]
    assert client.uploads.create(source)["id"] == "up-1"
    request = route.calls.last.request
    assert request.content == payload
    assert request.headers["Content-Type"] == "application/octet-stream"


def test_upload_text_file_is_refused(client: TikiAPI) -> None:
    with pytest.raises(TypeError):
        client.uploads.create(io.StringIO("text"))  # type: ignore[arg-type]


# ── Chat ───────────────────────────────────────────────────────────────────────────────────────────────


def test_chat(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/chat/completions").respond(
        json={"id": "c1", "choices": [{"index": 0, "message": {"role": "assistant", "content": "Hi"}}]}
    )
    answer = client.chat.completions.create(
        model="text-model", messages=[{"role": "user", "content": "Hello"}], temperature=0.2
    )
    assert answer["choices"][0]["message"]["content"] == "Hi"
    assert body_of(route.calls.last.request) == {
        "model": "text-model",
        "messages": [{"role": "user", "content": "Hello"}],
        "temperature": 0.2,
    }


SSE = (
    b": keep-alive\n\n"
    b'data: {"id":"c1","choices":[{"index":0,"delta":{"content":"Hel"}}]}\n\n'
    b'data: {"id":"c1","choices":[{"index":0,"delta":{"content":"lo"}}]}\n\n'
    b"data: [DONE]\n\n"
)


def test_chat_stream(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/chat/completions").respond(content=SSE, headers={"Content-Type": "text/event-stream"})
    stream = client.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}], stream=True)
    text = "".join(chunk["choices"][0]["delta"]["content"] for chunk in stream)
    assert text == "Hello"
    assert body_of(route.calls.last.request)["stream"] is True


def test_chat_stream_error_raises_at_create(client: TikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/chat/completions").respond(
        401, json={"error": {"code": "invalid_api_key", "message": "Bad key.", "retryable": False, "docs_url": "x"}}
    )
    with pytest.raises(Exception) as caught:
        client.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}], stream=True)
    assert getattr(caught.value, "code", None) == "invalid_api_key"


# ── Audio ──────────────────────────────────────────────────────────────────────────────────────────────


def test_speech(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/audio/speech").respond(json={"id": "s1", "object": "audio.speech", "url": "https://a/x.mp3"})
    assert client.audio.speech.create(model="voice", input="Hello", voice="v1")["url"] == "https://a/x.mp3"
    assert body_of(route.calls.last.request) == {"model": "voice", "input": "Hello", "voice": "v1"}


def test_speech_bytes(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/audio/speech").respond(content=b"ID3mp3", headers={"Content-Type": "audio/mpeg"})
    assert client.audio.speech.create_bytes(model="voice", input="Hello") == b"ID3mp3"
    assert route.calls.last.request.headers["Accept"] == "audio/mpeg"


def test_transcription_url(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/audio/transcriptions").respond(json={"text": "hello"})
    result = client.audio.transcriptions.create(model="stt", url="https://a/x.mp3", language="en")
    assert result["text"] == "hello"
    assert body_of(route.calls.last.request) == {"model": "stt", "url": "https://a/x.mp3", "language": "en"}


def test_transcription_file_multipart(client: TikiAPI, api: respx.MockRouter, tmp_path: Path) -> None:
    route = api.post("/v1/audio/transcriptions").respond(text="1\n00:00:00,000 --> 00:00:01,000\nhello\n")
    audio = tmp_path / "talk.mp3"
    audio.write_bytes(b"ID3data")
    result = client.audio.transcriptions.create(
        model="stt", file=audio, response_format="srt", timestamp_granularities=["word", "segment"], temperature=0
    )
    assert isinstance(result, str) and "hello" in result
    request = route.calls.last.request
    assert request.headers["Content-Type"].startswith("multipart/form-data")
    raw = request.content
    assert b'name="model"\r\n\r\nstt' in raw
    assert b'name="response_format"\r\n\r\nsrt' in raw
    assert b'name="timestamp_granularities[]"\r\n\r\nword' in raw
    assert b'name="timestamp_granularities[]"\r\n\r\nsegment' in raw
    assert b'filename="talk.mp3"' in raw
    assert b"ID3data" in raw


def test_transcription_needs_one_source(client: TikiAPI) -> None:
    with pytest.raises(ValueError):
        client.audio.transcriptions.create(model="stt")
    with pytest.raises(ValueError):
        client.audio.transcriptions.create(model="stt", file=b"x", url="https://a/x.mp3")


# ── Characters ─────────────────────────────────────────────────────────────────────────────────────────


def test_characters(client: TikiAPI, api: respx.MockRouter) -> None:
    created = api.post("/v1/characters").respond(201, json={"id": "ch_1", "name": "Kate"})
    api.get("/v1/characters").respond(json={"object": "list", "data": [{"id": "ch_1", "name": "Kate"}]})
    api.get("/v1/characters/ch_1").respond(json={"id": "ch_1", "name": "Kate"})
    api.delete("/v1/characters/ch_1").respond(json={"id": "ch_1", "object": "character", "deleted": True})
    assert client.characters.create(name="Kate", face_image="up-1")["id"] == "ch_1"
    assert body_of(created.calls.last.request) == {"name": "Kate", "face_image": "up-1"}
    assert client.characters.list()["data"][0]["name"] == "Kate"
    assert client.characters.get("ch_1")["name"] == "Kate"
    assert client.characters.delete("ch_1")["deleted"] is True


# ── Edits ──────────────────────────────────────────────────────────────────────────────────────────────


def test_edits(client: TikiAPI, api: respx.MockRouter) -> None:
    created = api.post("/v1/edits").respond(202, json=edit())
    api.get("/v1/edits/edit_1").respond(json=edit("running"))
    listing = api.get("/v1/edits").respond(json={"object": "list", "data": [edit()], "next": None})
    api.post("/v1/edits/edit_1/cancel").respond(json=edit("canceled"))
    assert client.edits.create(operation="reframe", input="https://a/x.mp4", aspect_ratio="9:16")["id"] == "edit_1"
    request = created.calls.last.request
    assert body_of(request) == {"operation": "reframe", "input": "https://a/x.mp4", "aspect_ratio": "9:16"}
    assert request.headers["Idempotency-Key"]
    assert client.edits.get("edit_1")["status"] == "running"
    assert client.edits.list(limit=3)["next"] is None
    assert dict(listing.calls.last.request.url.params) == {"limit": "3"}
    assert client.edits.cancel("edit_1")["status"] == "canceled"


def test_edit_and_wait(client: TikiAPI, api: respx.MockRouter) -> None:
    created = api.post("/v1/edits").respond(202, json=edit())
    api.get("/v1/edits/edit_1").mock(
        side_effect=[httpx.Response(200, json=edit("running")), httpx.Response(200, json=edit("succeeded"))]
    )
    result = client.edits.create_and_wait(
        operation="assemble", clips=[{"url": "https://a/1.mp4"}, {"url": "https://a/2.mp4", "end": 3}]
    )
    assert result["status"] == "succeeded"
    assert body_of(created.calls.last.request)["clips"][1] == {"url": "https://a/2.mp4", "end": 3}
    api.get("/v1/edits/edit_1").respond(json=edit("succeeded"))
    assert client.edits.edit_and_wait(operation="reframe", input="up-1", aspect_ratio="1:1")["status"] == "succeeded"
    assert client.edits.wait("edit_1")["status"] == "succeeded"


# ── Client set-up ──────────────────────────────────────────────────────────────────────────────────────


def test_key_from_environment(monkeypatch: pytest.MonkeyPatch, api: respx.MockRouter) -> None:
    monkeypatch.setenv("TIKIAPI_API_KEY", "tk_test_env")
    monkeypatch.setenv("TIKIAPI_BASE_URL", BASE + "/")
    route = api.get("/v1/status").respond(json={})
    with TikiAPI() as client:
        assert client.api_key == "tk_test_env"
        assert client.base_url == BASE
        client.status.get()
    assert route.calls.last.request.headers["Authorization"] == "Bearer tk_test_env"


def test_no_key_sends_no_authorization(monkeypatch: pytest.MonkeyPatch, api: respx.MockRouter) -> None:
    monkeypatch.delenv("TIKIAPI_API_KEY", raising=False)
    route = api.get("/v1/models").respond(json={"object": "list", "data": []})
    with TikiAPI(base_url=BASE) as client:
        client.models.list()
    assert "Authorization" not in route.calls.last.request.headers


def test_own_http_client_is_left_open(api: respx.MockRouter) -> None:
    api.get("/v1/status").respond(json={})
    own = httpx.Client(headers={"X-Mine": "1"})
    with TikiAPI(api_key=KEY, base_url=BASE, http_client=own, default_headers={"X-Extra": "2"}) as client:
        client.status.get()
    assert not own.is_closed
    request = api.calls.last.request
    assert request.headers["X-Extra"] == "2"
    own.close()


def test_typed_results_are_plain_dicts(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/generations/gen_1").respond(json=generation("succeeded"))
    result: Dict[str, Any] = dict(client.generations.get("gen_1"))
    assert isinstance(result, dict)
