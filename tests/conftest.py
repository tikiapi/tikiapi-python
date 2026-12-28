from __future__ import annotations

import json
from typing import Any, AsyncIterator, Dict, Iterator, List

import httpx
import pytest
import respx

from tikiapi import AsyncTikiAPI, TikiAPI, _base

BASE = "https://api.test"
KEY = "tk_test_unit"


def generation(status: str = "queued", **extra: Any) -> Dict[str, Any]:
    body: Dict[str, Any] = {
        "id": "gen_1",
        "object": "generation",
        "model": "some-video-model",
        "status": status,
        "mode": "test",
        "price": "0.50",
        "charged": "0.00",
        "input": {},
        "outputs": [],
        "error": None,
        "end_user": None,
        "metadata": {},
        "created_at": "2026-12-28T00:00:00Z",
        "finished_at": None,
    }
    if status == "succeeded":
        body["outputs"] = [
            {
                "url": "https://cdn.example/out.mp4",
                "content_type": "video/mp4",
                "bytes": 10,
                "preview_url": None,
                "expires_at": None,
            }
        ]
        body["finished_at"] = "2026-12-28T00:01:00Z"
    if status == "failed":
        body["error"] = {"code": "generation_failed", "message": "The model could not make it."}
    body.update(extra)
    return body


def edit(status: str = "queued") -> Dict[str, Any]:
    return {"id": "edit_1", "object": "edit", "operation": "reframe", "status": status, "outputs": [], "error": None}


def error_body(code: str, message: str, *, retryable: bool = False, **extra: Any) -> Dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "retryable": retryable,
            "docs_url": f"https://tikiapi.com/docs/errors/{code}",
            **extra,
        }
    }


def body_of(request: httpx.Request) -> Any:
    return json.loads(request.content)


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> List[float]:
    """Retries and polling pause instantly; the pauses asked for are recorded."""
    calls: List[float] = []

    async def async_sleep(seconds: float) -> None:
        calls.append(seconds)

    monkeypatch.setattr(_base, "_sleep", calls.append)
    monkeypatch.setattr(_base, "_async_sleep", async_sleep)
    return calls


@pytest.fixture
def api(sleeps: List[float]) -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=BASE, assert_all_called=False) as router:
        yield router


@pytest.fixture
def client(api: respx.MockRouter) -> Iterator[TikiAPI]:
    with TikiAPI(api_key=KEY, base_url=BASE) as c:
        yield c


@pytest.fixture
async def aclient(api: respx.MockRouter) -> AsyncIterator[AsyncTikiAPI]:
    async with AsyncTikiAPI(api_key=KEY, base_url=BASE) as c:
        yield c
