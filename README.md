<p align="center"><a href="https://tikiapi.com"><img src="https://raw.githubusercontent.com/tikiapi/tikiapi-python/main/.github/assets/banner-light.webp" alt="TikiAPI for Python: cheaper video generation API" width="100%"></a></p>

# TikiAPI Python library

[![PyPI](https://img.shields.io/pypi/v/tikiapi.svg)](https://pypi.org/project/tikiapi/)
[![Python](https://img.shields.io/pypi/pyversions/tikiapi.svg)](https://pypi.org/project/tikiapi/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Cheaper video generation API: Seedance, Kling, Wan, Gemini Omni and more.** One key for video, image,
music, speech and text models. Pay per use, and see the price of every order before you place it.

This is the official Python client for the [TikiAPI](https://tikiapi.com) REST API. It is fully typed, comes
with a sync and an async client, waits for results for you and retries safely.

## Install

```bash
pip install tikiapi
```

You need Python 3.10 or newer. Get a key in your dashboard at [tikiapi.com](https://tikiapi.com) and set it:

```bash
export TIKIAPI_API_KEY="tk_live_..."
```

Test keys (`tk_test_…`) return sample results and are never charged, so you can wire up your code first.

## Quick start: a video

```python
from tikiapi import TikiAPI

client = TikiAPI()  # reads TIKIAPI_API_KEY
video = client.generations.create_and_wait(
    model="seedance-2.6", prompt="A golden retriever surfing a wave at sunset", duration=5, aspect_ratio="9:16"
)
print(video["outputs"][0]["url"])
```

`create_and_wait` places the order, polls it until it is done and returns it. Result links are temporary, so
download what you want to keep.

## Models and prices

Model ids, limits and prices change, so read them from the API instead of hardcoding them:

```python
for model in client.models.list()["data"]:
    price = model["pricing"][0]
    print(model["kind"], model["id"], price["usd"], "per", price["unit"])

estimate = client.generations.estimate(model="kling-4.5", duration=10, resolution="1080p")
print(estimate["price"], estimate["can_order_now"])  # nothing is made or charged
```

Each model's `capabilities` lists its resolutions, aspect ratios, seconds and how many reference files it takes.

## Video

```python
# Kling: animate your own photo (it becomes the first frame)
photo = client.uploads.create("photo.jpg")  # a path, bytes or an open binary file; kept for 48 hours
clip = client.generations.create_and_wait(
    model="kling-4.5", prompt="She turns and smiles", images=[photo["id"]], image_mode="first_frame", duration=5
)

# Wan: reference images, printing progress
clip = client.generations.create_and_wait(
    model="wan-3.0",
    prompt="The cat from the photo plays the piano",
    images=["https://example.com/cat.jpg"],
    duration=5,
    resolution="720p",
    on_progress=lambda g: print(g["status"]),
)
```

If you don't want to wait, `create()` answers at once with an id. Read the order later with `get()`, or pass a
`webhook_url` and the API POSTs the finished order to you.

```python
order = client.generations.create(model="seedance-2.6", prompt="...", duration=5, webhook_url="https://you.example/hook")
order = client.generations.get(order["id"])   # queued, running, succeeded, failed or canceled
client.generations.cancel(order["id"])        # only while it is queued
page = client.generations.list(limit=20)      # newest first; pass page["next"] as before= for more
```

You can send up to 100 orders in one call:

```python
result = client.generations.batch([{"model": "seedance-2.6", "prompt": p, "duration": 5} for p in prompts])
print(result["placed"], result["refused"])
```

## Images

```python
image = client.generations.create_and_wait(
    model="nano-banana-pro", prompt="A neon tiki bar on a rainy night", resolution="2K", aspect_ratio="16:9"
)
print(image["outputs"][0]["url"])
```

## Chat

Every text model speaks OpenAI's chat completions format:

```python
answer = client.chat.completions.create(
    model="claude-sonnet-5.6", messages=[{"role": "user", "content": "Write a 10-word video prompt about Tokyo."}]
)
print(answer["choices"][0]["message"]["content"])

stream = client.chat.completions.create(model="claude-sonnet-5.6", messages=messages, stream=True)
for chunk in stream:
    print(chunk["choices"][0]["delta"].get("content") or "", end="")
```

Other OpenAI fields (`temperature`, `max_tokens`, `tools`, `response_format` …) go in as keyword arguments.
OpenAI's own SDK also works with `base_url="https://api.tikiapi.com/v1"` and your TikiAPI key.

## Music, speech and transcription

```python
song = client.generations.create_and_wait(model="suno-v6", prompt="An upbeat surf-rock song about a tiki bar")

voices = [m["id"] for m in client.models.list()["data"] if m.get("audio", {}).get("task") == "speech"]
speech = client.audio.speech.create(model=voices[0], input="Hello from TikiAPI!")
print(speech["url"])  # create_bytes() returns the MP3 itself

text = client.audio.transcriptions.create(model="whisper-large-v3", file="talk.mp3")
print(text["text"])   # response_format="srt" or "vtt" returns subtitles as a string
```

## Characters

Save a person once and keep them the same in every order:

```python
kate = client.characters.create(name="Kate", face_image=client.uploads.create("kate.jpg")["id"])
clip = client.generations.create_and_wait(
    model="seedance-2.6", prompt="Kate walks into a café", character_id=kate["id"], duration=5
)
```

`client.characters` also has `list`, `get` and `delete`.

## Edits

Reframe, cut, join and caption clips:

```python
vertical = client.edits.create_and_wait(operation="reframe", input=clip["outputs"][0]["url"], aspect_ratio="9:16")
joined = client.edits.create_and_wait(operation="assemble", clips=[{"url": first_url}, {"url": second_url, "end": 4}])
```

`client.edits` also has `create`, `get`, `list` and `cancel`.

## Account, usage and status

```python
account = client.account.get()
print(account["balance"]["available"], account["at_once"]["video"])  # USD left, and video orders at once

usage = client.usage.get(from_="2026-12-01", to="2026-12-31", group_by=["day", "model"])
status = client.status.get()  # whether each group of models works right now
```

## Async

`AsyncTikiAPI` has the same resources and methods. Await them:

```python
import asyncio
from tikiapi import AsyncTikiAPI

async def main() -> None:
    async with AsyncTikiAPI() as client:
        videos = await asyncio.gather(*[
            client.generations.create_and_wait(model="seedance-2.6", prompt=p, duration=5)
            for p in ["a red fox in snow", "a lighthouse in a storm"]
        ])
        print([v["outputs"][0]["url"] for v in videos])

asyncio.run(main())
```

`on_progress` can be a plain function or an async one.

## Errors and retries

Every error is a `TikiAPIError` that carries the API's error fields:

```python
from tikiapi import JobFailedError, TikiAPIError, WaitTimeoutError

try:
    video = client.generations.create_and_wait(model="seedance-2.6", prompt="...", duration=5, timeout=600)
except JobFailedError as err:    # the order ended failed or canceled; nothing was charged
    print(err.code, err.message, err.job["id"])
except WaitTimeoutError as err:  # still running after `timeout` seconds; it keeps going
    print("check later:", err.job["id"])
except TikiAPIError as err:      # anything else: a bad request, the balance, a rate limit, the network
    print(err.status, err.code, err.message, err.hint, err.request_id)
```

If something looks wrong, send the `request_id` to support. The error codes are listed at
[tikiapi.com/docs/errors](https://tikiapi.com/docs/errors).

Reads are retried on 429, 5xx and dropped connections: twice by default, and the client follows `Retry-After`.
Orders, batches and edits go out with an `Idempotency-Key`, so they are retried too and are never placed or
charged twice. Pass your own `idempotency_key=` to make repeating a whole call safe as well. Chat, audio,
uploads, characters and cancels are not retried.

## Configuration

```python
client = TikiAPI(
    api_key="tk_live_...",  # default: the TIKIAPI_API_KEY environment variable
    timeout=60.0,           # seconds per request; chat and audio wait up to 10 minutes
    max_retries=2,
    http_client=None,       # your own httpx.Client, for example for a proxy
)
```

Results are plain `dict` objects typed with the `TypedDict`s in `tikiapi.types`, so your editor completes
their fields. `models.list()` and `status.get()` work without a key.

## Links

- API docs: [tikiapi.com/docs](https://tikiapi.com/docs)
- MCP server for Claude, Cursor and other agents: [tikiapi.com/mcp](https://tikiapi.com/mcp)
- OpenAPI document: [api.tikiapi.com/openapi.json](https://api.tikiapi.com/openapi.json)

## License

MIT
