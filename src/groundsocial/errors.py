"""Errors raised by the Groundsocial client."""

from __future__ import annotations

from typing import Any, Mapping, Optional


class GroundsocialError(Exception):
    """An error response from the API.

    Every Groundsocial error has a ``code`` to branch on, a ``hint`` that says what to do next and a
    ``retryable`` flag. See https://groundsocial.dev/docs/errors
    """

    def __init__(
        self,
        code: str,
        message: str,
        *,
        hint: Optional[str] = None,
        status: Optional[int] = None,
        retryable: bool = False,
        retry_after: Optional[float] = None,
        request_id: Optional[str] = None,
        docs_url: Optional[str] = None,
        body: Any = None,
    ) -> None:
        super().__init__(f"{code}: {message}" + (f" ({hint})" if hint else ""))
        self.code = code
        self.message = message
        self.hint = hint
        self.status = status
        self.retryable = retryable
        self.retry_after = retry_after
        self.request_id = request_id
        self.docs_url = docs_url
        self.body = body

    @classmethod
    def from_response(cls, status: int, body: Any, headers: Mapping[str, str]) -> "GroundsocialError":
        err = body.get("error") if isinstance(body, dict) else None
        if not isinstance(err, dict):
            err = {"code": f"http_{status}", "message": str(body)[:500]}
        retry_after: Optional[float] = None
        try:
            if headers.get("retry-after") is not None:
                retry_after = float(headers["retry-after"])
        except ValueError:
            pass
        return cls(
            code=str(err.get("code") or f"http_{status}"),
            message=str(err.get("message") or ""),
            hint=err.get("hint"),
            status=status,
            retryable=bool(err.get("retryable", False)),
            retry_after=retry_after,
            request_id=err.get("request_id") or headers.get("x-request-id"),
            docs_url=err.get("docs_url"),
            body=body,
        )

    def to_dict(self) -> dict:
        """A compact, JSON-friendly form that agents can read."""
        return {
            k: v
            for k, v in {
                "code": self.code,
                "message": self.message,
                "hint": self.hint,
                "status": self.status,
                "retryable": self.retryable,
                "request_id": self.request_id,
            }.items()
            if v is not None
        }
