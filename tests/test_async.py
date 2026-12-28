from __future__ import annotations

import asyncio
import datetime as dt
from pathlib import Path
from typing import List

import httpx
import pytest
import respx

from tikiapi import AsyncTikiAPI, JobFailedError, TikiAPIError, WaitTimeoutError

from .conftest import BASE, KEY, body_of, edit, generation
from .test_sync import SSE


async def test_models_status_account_usage(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/models").respond(json={"object": "list", "data": [{"id": "m1"}]})
    api.get("/v1/status").respond(json={"object": "status", "groups": []})
    api.get("/v1/account").respond(json={"object": "account", "key_mode": "test"})
    usage = api.get("/v1/usage").respond(json={"object": "usage"})
    assert (await aclient.models.list())["data"][0]["id"] == "m1"
    assert (await aclient.status.get())["groups"] == []
    assert (await aclient.account.get())["key_mode"] == "test"
    await aclient.usage.get(from_=dt.date(2026, 12, 1), group_by="day", end_user="u1", key_id="k1")
    assert dict(usage.calls.last.request.url.params) == {
        "from": "2026-12-01",
        "group_by": "day",
        "end_user": "u1",
        "key_id": "k1",
    }


async def test_generations(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    created = api.post("/v1/generations").respond(202, json=generation())
    estimate = api.post("/v1/generations/estimate").respond(
        json={"object": "estimate", "model": "m", "price": "0.10", "can_order_now": True}
    )
    batch = api.post("/v1/generations/batch").respond(json={"object": "list", "placed": 2, "refused": 0, "data": []})
    api.get("/v1/generations/gen_1").respond(json=generation("running"))
    listing = api.get("/v1/generations").respond(json={"object": "list", "data": [], "next": None})
    api.post("/v1/generations/gen_1/cancel").respond(json=generation("canceled"))

    assert (await aclient.generations.create(model="m", prompt="p", wait=30))["id"] == "gen_1"
    assert created.calls.last.request.headers["Prefer"] == "wait=30"
    assert created.calls.last.request.headers["Idempotency-Key"]
    assert (await aclient.generations.estimate(model="m"))["price"] == "0.10"
    assert body_of(estimate.calls.last.request) == {"model": "m"}
    result = await aclient.generations.batch([{"model": "m"}, {"model": "m"}], webhook_url="https://me/hook")
    assert result["placed"] == 2
    assert body_of(batch.calls.last.request)["webhook_url"] == "https://me/hook"
    assert (await aclient.generations.get("gen_1"))["status"] == "running"
    assert (await aclient.generations.list(end_user="u1"))["next"] is None
    assert dict(listing.calls.last.request.url.params) == {"end_user": "u1"}
    assert (await aclient.generations.cancel("gen_1"))["status"] == "canceled"


async def test_create_and_wait_with_async_progress(
    aclient: AsyncTikiAPI, api: respx.MockRouter, sleeps: List[float]
) -> None:
    api.post("/v1/generations").respond(202, json=generation("queued"))
    api.get("/v1/generations/gen_1").mock(
        side_effect=[httpx.Response(200, json=generation("running")), httpx.Response(200, json=generation("succeeded"))]
    )
    seen: List[str] = []

    async def progress(g: object) -> None:
        seen.append(g["status"])  # type: ignore[index]

    result = await aclient.generations.create_and_wait(model="m", prompt="p", poll_interval=1, on_progress=progress)
    assert result["status"] == "succeeded"
    assert seen == ["queued", "running", "succeeded"]
    assert sleeps == [1, 1]
    api.get("/v1/generations/gen_1").respond(json=generation("succeeded"))
    assert (await aclient.generations.wait("gen_1", on_progress=lambda g: None))["status"] == "succeeded"


async def test_create_and_wait_failed(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/generations").respond(202, json=generation("canceled"))
    with pytest.raises(JobFailedError) as caught:
        await aclient.generations.create_and_wait(model="m", prompt="p")
    assert caught.value.job["status"] == "canceled"
    assert isinstance(caught.value, TikiAPIError)


async def test_create_and_wait_timeout(api: respx.MockRouter, monkeypatch: pytest.MonkeyPatch) -> None:
    from tikiapi import _base

    monkeypatch.setattr(_base, "_async_sleep", asyncio.sleep)
    api.post("/v1/generations").respond(202, json=generation("queued"))
    api.get("/v1/generations/gen_1").respond(json=generation("running"))
    async with AsyncTikiAPI(api_key=KEY, base_url=BASE) as client:
        with pytest.raises(WaitTimeoutError) as caught:
            await client.generations.create_and_wait(model="m", prompt="p", poll_interval=0.01, timeout=0.05)
    assert caught.value.job["id"] == "gen_1"


async def test_uploads(aclient: AsyncTikiAPI, api: respx.MockRouter, tmp_path: Path) -> None:
    route = api.post("/v1/uploads").respond(201, json={"id": "up-1", "url": "https://files.example/up-1"})
    target = tmp_path / "clip.mp4"
    target.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    assert (await aclient.uploads.create(target))["id"] == "up-1"
    assert route.calls.last.request.content == b"\x00\x00\x00\x18ftypmp42"


async def test_chat(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json={"choices": [{"index": 0, "message": {"role": "assistant", "content": "Hi"}}]}),
            httpx.Response(200, content=SSE, headers={"Content-Type": "text/event-stream"}),
        ]
    )
    answer = await aclient.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}])
    assert answer["choices"][0]["message"]["content"] == "Hi"
    stream = await aclient.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}], stream=True)
    parts = [chunk["choices"][0]["delta"]["content"] async for chunk in stream]
    assert "".join(parts) == "Hello"


async def test_audio(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/audio/speech").mock(
        side_effect=[
            httpx.Response(200, json={"id": "s1", "url": "https://a/x.mp3"}),
            httpx.Response(200, content=b"ID3", headers={"Content-Type": "audio/mpeg"}),
        ]
    )
    stt = api.post("/v1/audio/transcriptions").mock(
        side_effect=[httpx.Response(200, json={"text": "hi"}), httpx.Response(200, text="hi")]
    )
    assert (await aclient.audio.speech.create(model="v", input="hi"))["url"] == "https://a/x.mp3"
    assert await aclient.audio.speech.create_bytes(model="v", input="hi") == b"ID3"
    assert (await aclient.audio.transcriptions.create(model="s", file=b"ID3", response_format="verbose_json"))[
        "text"
    ] == "hi"
    assert stt.calls.last.request.headers["Content-Type"].startswith("multipart/form-data")
    assert await aclient.audio.transcriptions.create(model="s", url="https://a/x.mp3", response_format="text") == "hi"
    assert body_of(stt.calls.last.request)["response_format"] == "text"


async def test_characters(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/characters").respond(201, json={"id": "ch_1", "name": "Kate"})
    api.get("/v1/characters").respond(json={"object": "list", "data": []})
    api.get("/v1/characters/ch_1").respond(json={"id": "ch_1", "name": "Kate"})
    api.delete("/v1/characters/ch_1").respond(json={"deleted": True})
    assert (await aclient.characters.create(name="Kate", face_image="up-1", notes="red hair"))["id"] == "ch_1"
    assert (await aclient.characters.list())["data"] == []
    assert (await aclient.characters.get("ch_1"))["name"] == "Kate"
    assert (await aclient.characters.delete("ch_1"))["deleted"] is True


async def test_edits(aclient: AsyncTikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/edits").respond(202, json=edit())
    api.get("/v1/edits").respond(json={"object": "list", "data": []})
    api.post("/v1/edits/edit_1/cancel").respond(json=edit("canceled"))
    api.get("/v1/edits/edit_1").mock(
        side_effect=[httpx.Response(200, json=edit("running")), httpx.Response(200, json=edit("succeeded"))]
    )
    assert (await aclient.edits.create(operation="reframe", input="up-1", aspect_ratio="9:16"))["id"] == "edit_1"
    assert (await aclient.edits.list())["data"] == []
    assert (await aclient.edits.cancel("edit_1"))["status"] == "canceled"
    done = await aclient.edits.create_and_wait(operation="reframe", input="up-1", aspect_ratio="9:16")
    assert done["status"] == "succeeded"
    api.get("/v1/edits/edit_1").respond(json=edit("succeeded"))
    assert (await aclient.edits.get("edit_1"))["status"] == "succeeded"
    assert (await aclient.edits.edit_and_wait(operation="reframe", input="x", aspect_ratio="1:1"))[
        "status"
    ] == "succeeded"
    assert (await aclient.edits.wait("edit_1"))["status"] == "succeeded"
