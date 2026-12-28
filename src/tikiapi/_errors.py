from __future__ import annotations

from typing import Any, Mapping, Optional

import httpx

__all__ = ["JobFailedError", "TikiAPIError", "WaitTimeoutError"]


class TikiAPIError(Exception):
    """Every error the client raises.

    API errors carry the fields of the API's error object (``code``, ``message``, ``hint``, ``path``,
    ``retryable``, ``request_id``, ``docs_url``) plus the HTTP ``status``. Errors that never reached the
    API (a dropped connection, a timeout) have ``status=None`` and ``code="connection_error"``.
    """

    status: Optional[int]
    code: str
    message: str
    request_id: Optional[str]
    retryable: Optional[bool]
    hint: Optional[str]
    path: Optional[str]
    docs_url: Optional[str]
    body: Any
    headers: Mapping[str, str]

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        code: str = "unknown",
        request_id: Optional[str] = None,
        retryable: Optional[bool] = None,
        hint: Optional[str] = None,
        path: Optional[str] = None,
        docs_url: Optional[str] = None,
        body: Any = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.request_id = request_id
        self.retryable = retryable
        self.hint = hint
        self.path = path
        self.docs_url = docs_url
        self.body = body
        self.headers = dict(headers or {})

    def __str__(self) -> str:
        head = f"{self.status} {self.code}" if self.status is not None else self.code
        text = f"{head}: {self.message}"
        if self.path:
            text += f" (at {self.path})"
        if self.hint:
            text += f" Hint: {self.hint}"
        if self.request_id:
            text += f" [request id {self.request_id}]"
        return text

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(status={self.status!r}, code={self.code!r}, "
            f"message={self.message!r}, request_id={self.request_id!r})"
        )

    @classmethod
    def from_response(cls, response: httpx.Response) -> TikiAPIError:
        """Builds the error from an API answer in the documented ``{"error": {...}}`` shape."""
        request_id = response.headers.get("x-request-id")
        try:
            body: Any = response.json()
        except ValueError:
            body = None
        info = body.get("error") if isinstance(body, dict) else None
        if not isinstance(info, dict):
            text = response.text.strip()[:500] if body is None else ""
            return cls(
                text or response.reason_phrase or "Request failed",
                status=response.status_code,
                code="http_error",
                request_id=request_id,
                body=body if body is not None else response.text,
                headers=response.headers,
            )

        def text_of(key: str) -> Optional[str]:
            value = info.get(key)
            return value if isinstance(value, str) else None

        retryable = info.get("retryable")
        return cls(
            text_of("message") or "Request failed",
            status=response.status_code,
            code=text_of("code") or "unknown",
            request_id=text_of("request_id") or request_id,
            retryable=retryable if isinstance(retryable, bool) else None,
            hint=text_of("hint"),
            path=text_of("path"),
            docs_url=text_of("docs_url"),
            body=body,
            headers=response.headers,
        )


class WaitTimeoutError(TikiAPIError):
    """``create_and_wait`` ran out of time. The job keeps running: ``job`` is its last known state."""

    job: Mapping[str, Any]

    def __init__(self, message: str, *, job: Mapping[str, Any]) -> None:
        super().__init__(message, code="wait_timeout", retryable=True, body=job)
        self.job = job


class JobFailedError(TikiAPIError):
    """``create_and_wait`` saw the job end as ``failed`` or ``canceled``. ``job`` is the finished object;
    ``code`` and ``message`` come from its ``error`` field. Nothing is charged for a failed job."""

    job: Mapping[str, Any]

    def __init__(self, job: Mapping[str, Any]) -> None:
        error = job.get("error")
        info: Mapping[str, Any] = error if isinstance(error, dict) else {}
        status = job.get("status")
        code = info.get("code")
        message = info.get("message")
        docs_url = info.get("docs_url")
        super().__init__(
            message if isinstance(message, str) else f"The job ended as {status}.",
            code=code if isinstance(code, str) else str(status or "failed"),
            docs_url=docs_url if isinstance(docs_url, str) else None,
            retryable=info.get("retryable") if isinstance(info.get("retryable"), bool) else None,
            body=job,
        )
        self.job = job
