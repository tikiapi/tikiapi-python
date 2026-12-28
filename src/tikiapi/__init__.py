"""The official Python client for TikiAPI: AI video, images, music and text in one API.

from tikiapi import TikiAPI

client = TikiAPI()  # reads TIKIAPI_API_KEY
video_models = [m["id"] for m in client.models.list()["data"] if m["kind"] == "video"]
"""

from . import types
from ._base import AsyncStream, Stream
from ._client import AsyncTikiAPI, TikiAPI
from ._errors import JobFailedError, TikiAPIError, WaitTimeoutError
from ._utils import FINAL_STATUSES
from ._version import __version__

__all__ = [
    "FINAL_STATUSES",
    "AsyncStream",
    "AsyncTikiAPI",
    "JobFailedError",
    "Stream",
    "TikiAPI",
    "TikiAPIError",
    "WaitTimeoutError",
    "__version__",
    "types",
]
