from __future__ import annotations

from typing import List

import httpx
import pytest
import respx

from tikiapi import AsyncTikiAPI, TikiAPI, TikiAPIError

from .conftest import BASE, KEY, error_body, generation


def test_error_fields(client: TikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/generations/estimate").respond(
        400,
        json=error_body(
            "invalid_parameter", "duration is too long.", path="duration", hint="Try 10.", request_id="req_1"
        ),
        headers={"x-request-id": "req_header"},
    )
    with pytest.raises(TikiAPIError) as caught:
        client.generations.estimate(model="m", duration=999)
    err = caught.value
    assert err.status == 400
    assert err.code == "invalid_parameter"
    assert err.message == "duration is too long."
    assert err.path == "duration"
    assert err.hint == "Try 10."
    assert err.request_id == "req_1"
    assert err.retryable is False
    assert err.docs_url == "https://tikiapi.com/docs/errors/invalid_parameter"
    assert "400 invalid_parameter" in str(err) and "req_1" in str(err)


def test_request_id_from_header(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/account").respond(
        401, json=error_body("invalid_api_key", "Bad key."), headers={"x-request-id": "req_h"}
    )
    with pytest.raises(TikiAPIError) as caught:
        client.account.get()
    assert caught.value.request_id == "req_h"
    assert caught.value.status == 401


def test_error_that_is_not_json(client: TikiAPI, api: respx.MockRouter) -> None:
    api.post("/v1/characters").respond(413, text="<html>Too large</html>")
    with pytest.raises(TikiAPIError) as caught:
        client.characters.create(name="a", face_image="b")
    assert caught.value.status == 413
    assert caught.value.code == "http_error"
    assert "Too large" in caught.value.message


def test_get_is_retried_on_5xx(client: TikiAPI, api: respx.MockRouter, sleeps: List[float]) -> None:
    route = api.get("/v1/status").mock(
        side_effect=[
            httpx.Response(502, text="bad gateway"),
            httpx.Response(503, json={}),
            httpx.Response(200, json={}),
        ]
    )
    client.status.get()
    assert route.call_count == 3
    assert len(sleeps) == 2 and all(0 < s <= 8 for s in sleeps)


def test_retries_give_up(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/models").respond(500, json=error_body("internal", "Oops.", retryable=True))
    with pytest.raises(TikiAPIError) as caught:
        client.models.list()
    assert route.call_count == 3  # first try + max_retries=2
    assert caught.value.code == "internal"


def test_429_honours_retry_after(client: TikiAPI, api: respx.MockRouter, sleeps: List[float]) -> None:
    route = api.get("/v1/account").mock(
        side_effect=[
            httpx.Response(
                429, json=error_body("rate_limited", "Slow down.", retryable=True), headers={"Retry-After": "7"}
            ),
            httpx.Response(200, json={"object": "account"}),
        ]
    )
    client.account.get()
    assert route.call_count == 2
    assert sleeps == [7.0]


def test_not_retried_when_the_api_says_so(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/account").respond(503, json=error_body("maintenance", "Down.", retryable=False))
    with pytest.raises(TikiAPIError):
        client.account.get()
    assert route.call_count == 1


def test_post_without_idempotency_is_not_retried(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/chat/completions").respond(503, json=error_body("unavailable", "Busy.", retryable=True))
    with pytest.raises(TikiAPIError):
        client.chat.completions.create(model="m", messages=[{"role": "user", "content": "x"}])
    assert route.call_count == 1
    cancel = api.post("/v1/generations/gen_1/cancel").respond(502)
    with pytest.raises(TikiAPIError):
        client.generations.cancel("gen_1")
    assert cancel.call_count == 1


def test_order_is_retried_with_the_same_idempotency_key(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.post("/v1/generations").mock(
        side_effect=[httpx.ConnectError("reset"), httpx.Response(502), httpx.Response(202, json=generation())]
    )
    client.generations.create(model="m", prompt="p")
    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert route.call_count == 3
    assert len(keys) == 1


def test_connection_error(client: TikiAPI, api: respx.MockRouter) -> None:
    route = api.get("/v1/status").mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(TikiAPIError) as caught:
        client.status.get()
    assert caught.value.status is None
    assert caught.value.code == "connection_error"
    assert route.call_count == 3


def test_max_retries_zero(api: respx.MockRouter) -> None:
    route = api.get("/v1/status").respond(503)
    with TikiAPI(api_key=KEY, base_url=BASE, max_retries=0) as client, pytest.raises(TikiAPIError):
        client.status.get()
    assert route.call_count == 1


def test_invalid_json_answer(client: TikiAPI, api: respx.MockRouter) -> None:
    api.get("/v1/status").respond(200, text="not json")
    with pytest.raises(TikiAPIError) as caught:
        client.status.get()
    assert caught.value.code == "invalid_response"


async def test_async_retries_and_errors(api: respx.MockRouter, sleeps: List[float]) -> None:
    route = api.get("/v1/status").mock(
        side_effect=[httpx.Response(503), httpx.Response(200, json={"object": "status"})]
    )
    failing = api.get("/v1/account").respond(404, json=error_body("not_found", "Nothing here."))
    network = api.get("/v1/models").mock(side_effect=httpx.ReadError("dropped"))
    async with AsyncTikiAPI(api_key=KEY, base_url=BASE) as client:
        assert (await client.status.get())["object"] == "status"
        assert route.call_count == 2
        with pytest.raises(TikiAPIError) as caught:
            await client.account.get()
        assert caught.value.code == "not_found" and failing.call_count == 1
        with pytest.raises(TikiAPIError) as dropped:
            await client.models.list()
        assert dropped.value.code == "connection_error" and network.call_count == 3
    assert len(sleeps) == 3
