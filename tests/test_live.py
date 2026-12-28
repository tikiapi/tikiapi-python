"""Calls the real API with TIKIAPI_API_KEY, free endpoints only: nothing is ordered or charged.

TIKIAPI_API_KEY=tk_test_... pytest tests/test_live.py
"""

from __future__ import annotations

import os
from typing import AsyncIterator, Iterator

import pytest

from tikiapi import AsyncTikiAPI, TikiAPI, TikiAPIError

pytestmark = pytest.mark.skipif(not os.environ.get("TIKIAPI_API_KEY"), reason="TIKIAPI_API_KEY is not set")


@pytest.fixture
def live() -> Iterator[TikiAPI]:
    with TikiAPI() as client:
        yield client


@pytest.fixture
async def alive() -> AsyncIterator[AsyncTikiAPI]:
    async with AsyncTikiAPI() as client:
        yield client


def test_models_list(live: TikiAPI) -> None:
    models = live.models.list()
    assert models["object"] == "list"
    assert {m["kind"] for m in models["data"]} >= {"video", "image", "text"}
    for model in models["data"]:
        assert model["id"] and model["pricing"] is not None


def test_status(live: TikiAPI) -> None:
    status = live.status.get()
    assert status["object"] == "status"
    assert all(group["state"] for group in status["groups"])


def test_account(live: TikiAPI) -> None:
    account = live.account.get()
    assert account["object"] == "account"
    assert account["balance"]["currency"] == "USD"
    assert account["key_mode"] in ("live", "test")


def test_estimate_is_free(live: TikiAPI) -> None:
    video = next(m for m in live.models.list()["data"] if m["kind"] == "video")
    seconds = video["capabilities"].get("min_seconds") or 5
    estimate = live.generations.estimate(model=video["id"], prompt="A lighthouse at dawn", duration=int(seconds))
    assert estimate["object"] == "estimate"
    assert estimate["model"] == video["id"]
    assert float(estimate["price"]) >= 0


def test_unknown_model_is_a_clean_error(live: TikiAPI) -> None:
    with pytest.raises(TikiAPIError) as caught:
        live.generations.estimate(model="no-such-model-for-sure")
    assert caught.value.status is not None and 400 <= caught.value.status < 500
    assert caught.value.code
    assert caught.value.request_id


async def test_async_free_calls(alive: AsyncTikiAPI) -> None:
    models = await alive.models.list()
    assert models["data"]
    assert (await alive.status.get())["object"] == "status"
    assert (await alive.account.get())["object"] == "account"
