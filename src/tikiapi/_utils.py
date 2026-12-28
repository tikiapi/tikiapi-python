from __future__ import annotations

import inspect
import os
import time
from typing import IO, Any, Awaitable, Callable, Mapping, Optional, Tuple, TypeVar, Union

from . import _base
from ._errors import JobFailedError, WaitTimeoutError

#: Statuses after which a generation or an edit never changes (GET /v1/generations/{id} ``status`` enum).
FINAL_STATUSES = frozenset({"succeeded", "failed", "canceled"})

J = TypeVar("J", bound=Mapping[str, Any])


def read_file(file: Union[str, os.PathLike[str], bytes, IO[bytes]], default_name: str = "file") -> Tuple[str, bytes]:
    """A file's name and bytes, from a path, raw bytes or a binary file object."""
    if isinstance(file, (bytes, bytearray, memoryview)):
        return default_name, bytes(file)
    if isinstance(file, (str, os.PathLike)):
        path = os.fspath(file)
        with open(path, "rb") as handle:
            return os.path.basename(path) or default_name, handle.read()
    if hasattr(file, "read"):
        data = file.read()
        if isinstance(data, str):
            raise TypeError("Open the file in binary mode ('rb').")
        name = getattr(file, "name", None)
        return (os.path.basename(name) if isinstance(name, str) and name else default_name), bytes(data)
    raise TypeError(f"Expected a path, bytes or a binary file object, got {type(file).__name__}.")


def _finish(job: J) -> J:
    if job.get("status") in ("failed", "canceled"):
        raise JobFailedError(job)
    return job


def _timed_out(job: Mapping[str, Any], timeout: float) -> WaitTimeoutError:
    return WaitTimeoutError(
        f"{job.get('id')} is still {job.get('status')} after {timeout:g} s; it keeps running. "
        "Check it later with get().",
        job=job,
    )


def wait_for(
    job: J,
    fetch: Callable[[str], J],
    *,
    poll_interval: float,
    timeout: Optional[float],
    on_progress: Optional[Callable[[J], Any]],
) -> J:
    started = time.monotonic()
    while True:
        if on_progress is not None:
            on_progress(job)
        if job.get("status") in FINAL_STATUSES:
            return _finish(job)
        elapsed = time.monotonic() - started
        if timeout is not None and elapsed >= timeout:
            raise _timed_out(job, timeout)
        pause = poll_interval if timeout is None else min(poll_interval, max(0.0, timeout - elapsed))
        _base._sleep(pause)
        job = fetch(str(job["id"]))


async def async_wait_for(
    job: J,
    fetch: Callable[[str], Awaitable[J]],
    *,
    poll_interval: float,
    timeout: Optional[float],
    on_progress: Optional[Callable[[J], Any]],
) -> J:
    started = time.monotonic()
    while True:
        if on_progress is not None:
            result = on_progress(job)
            if inspect.isawaitable(result):
                await result
        if job.get("status") in FINAL_STATUSES:
            return _finish(job)
        elapsed = time.monotonic() - started
        if timeout is not None and elapsed >= timeout:
            raise _timed_out(job, timeout)
        pause = poll_interval if timeout is None else min(poll_interval, max(0.0, timeout - elapsed))
        await _base._async_sleep(pause)
        job = await fetch(str(job["id"]))


def prefer_wait(wait: Optional[int]) -> Optional[dict[str, str]]:
    """The ``Prefer: wait=N`` header; the API holds the answer up to 60 seconds."""
    if wait is None:
        return None
    return {"Prefer": f"wait={max(0, min(int(wait), 60))}"}


def wait_timeout(client_timeout: Any, wait: Optional[int]) -> Any:
    """A read timeout long enough for ``Prefer: wait``."""
    if wait is None:
        return None
    base = client_timeout if isinstance(client_timeout, (int, float)) else _base.DEFAULT_TIMEOUT
    return float(base) + min(max(int(wait), 0), 60)
