"""Sync and async clients for the Groundsocial API."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional
from urllib.parse import quote

import httpx

from ._version import __version__
from .errors import GroundsocialError

DEFAULT_BASE_URL = "https://api.groundsocial.dev"
DEFAULT_TIMEOUT = 60.0
_PATH_PARAM = re.compile(r"\{([^}]+)\}")


@dataclass
class Endpoint:
    """One callable endpoint, as listed by ``GET /v1/utility/endpoints``."""

    id: str
    tool: str
    platform: str
    method: str
    path: str
    title: str = ""
    summary: str = ""
    credits: Optional[int] = None
    inputs: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Endpoint":
        return cls(
            id=d["id"],
            tool=d.get("tool") or d["id"].replace(".", "_"),
            platform=d.get("platform", ""),
            method=d.get("method", "GET").upper(),
            path=d["path"],
            title=d.get("title", ""),
            summary=d.get("summary", ""),
            credits=d.get("credits"),
            inputs=list(d.get("inputs") or []),
        )

    @property
    def path_params(self) -> List[str]:
        return _PATH_PARAM.findall(self.path)


@dataclass
class Response:
    """A parsed response plus the metering headers Groundsocial sends."""

    data: Any
    status_code: int
    request_id: Optional[str]
    credits_charged: Optional[int]
    credits_remaining: Optional[int]


def _int_header(headers: httpx.Headers, name: str) -> Optional[int]:
    value = headers.get(name)
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def _clean(params: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, value in (params or {}).items():
        if value is None:
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        elif isinstance(value, (list, tuple)):
            value = ",".join(str(v) for v in value)
        out[key] = value
    return out


def _build_request(
    endpoint: Endpoint, params: Mapping[str, Any]
) -> "tuple[str, str, Dict[str, Any], Optional[Dict[str, Any]]]":
    params = dict(params)
    path = endpoint.path
    for name in endpoint.path_params:
        if params.get(name) is None:
            raise GroundsocialError(
                code="invalid_request",
                message=f"{endpoint.id} needs the '{name}' input.",
                hint=f"Pass {name}=... (inputs: {', '.join(endpoint.inputs) or name}).",
                status=400,
            )
        path = path.replace("{" + name + "}", quote(str(params.pop(name)), safe=""))
    if endpoint.method == "GET":
        return endpoint.method, path, _clean(params), None
    body = {k: v for k, v in params.items() if v is not None}
    return endpoint.method, path, {}, body


def _response(r: httpx.Response) -> Response:
    try:
        data = r.json()
    except ValueError:
        data = r.text
    if r.status_code >= 400:
        raise GroundsocialError.from_response(r.status_code, data, r.headers)
    return Response(
        data=data,
        status_code=r.status_code,
        request_id=r.headers.get("x-request-id"),
        credits_charged=_int_header(r.headers, "x-credits-charged"),
        credits_remaining=_int_header(r.headers, "x-credits-remaining"),
    )


class _Base:
    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.api_key = api_key or os.environ.get("GROUNDSOCIAL_API_KEY")
        self.base_url = (base_url or os.environ.get("GROUNDSOCIAL_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self._endpoints: Optional[Dict[str, Endpoint]] = None

    def _headers(self) -> Dict[str, str]:
        h = {"user-agent": f"groundsocial-python/{__version__}", "accept": "application/json"}
        if self.api_key:
            h["authorization"] = f"Bearer {self.api_key}"
        return h

    def _index(self, data: Mapping[str, Any]) -> Dict[str, Endpoint]:
        index: Dict[str, Endpoint] = {}
        for raw in data.get("endpoints", []):
            ep = Endpoint.from_dict(raw)
            index[ep.id] = ep
            index[ep.tool] = ep
        return index

    def _lookup(self, endpoint_id: str) -> Endpoint:
        assert self._endpoints is not None
        ep = self._endpoints.get(endpoint_id) or self._endpoints.get(endpoint_id.replace(".", "_"))
        if ep is None:
            raise GroundsocialError(
                code="unknown_endpoint",
                message=f"No endpoint called '{endpoint_id}'.",
                hint="Use find('<task in plain words>') or endpoints() to see the ids.",
                status=404,
            )
        return ep


class Groundsocial(_Base):
    """Synchronous client.

    >>> gs = Groundsocial()  # reads GROUNDSOCIAL_API_KEY
    >>> gs.call("reddit.search.posts", q="mcp servers", limit=5)
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(api_key, base_url=base_url, timeout=timeout)
        self._http = http_client or httpx.Client(timeout=timeout)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Groundsocial":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def request(
        self, method: str, path: str, *, params: Optional[Mapping[str, Any]] = None, json: Any = None
    ) -> Response:
        """Send a raw request. ``path`` starts with ``/v1/``."""
        r = self._http.request(
            method.upper(), self.base_url + path, params=_clean(params), json=json, headers=self._headers()
        )
        return _response(r)

    def get(self, path: str, **params: Any) -> Any:
        return self.request("GET", path, params=params).data

    def endpoints(self, refresh: bool = False) -> List[Endpoint]:
        """Every callable endpoint (free, no key needed). Cached after the first call."""
        if self._endpoints is None or refresh:
            self._endpoints = self._index(self.get("/v1/utility/endpoints"))
        return list({ep.id: ep for ep in self._endpoints.values()}.values())

    def endpoint(self, endpoint_id: str) -> Endpoint:
        if self._endpoints is None:
            self.endpoints()
        return self._lookup(endpoint_id)

    def call_raw(self, endpoint_id: str, params: Optional[Mapping[str, Any]] = None) -> Response:
        """Call an endpoint by id (``reddit.search.posts``) or tool name (``reddit_search_posts``)."""
        method, path, query, body = _build_request(self.endpoint(endpoint_id), params or {})
        return self.request(method, path, params=query, json=body)

    def call(self, endpoint_id: str, **params: Any) -> Any:
        return self.call_raw(endpoint_id, params).data

    # Free helpers (cost 0 credits, no key needed)
    def platforms(self) -> Any:
        return self.get("/v1/platforms")

    def find(self, task: str, platform: Optional[str] = None) -> Any:
        """Endpoints that fit a task in plain words, ranked."""
        return self.get("/v1/utility/find", task=task, platform=platform)

    def resolve(self, input: str) -> Any:
        """Identify a URL, @handle or id: platform, endpoint to call and its inputs."""
        return self.get("/v1/utility/resolve", input=input)

    def plan(self, task: str) -> Any:
        """A task in plain words turned into a chain of calls with a cost estimate."""
        return self.get("/v1/utility/plan", task=task)


class AsyncGroundsocial(_Base):
    """Asynchronous client with the same methods as :class:`Groundsocial`."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        super().__init__(api_key, base_url=base_url, timeout=timeout)
        self._http = http_client or httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "AsyncGroundsocial":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def request(
        self, method: str, path: str, *, params: Optional[Mapping[str, Any]] = None, json: Any = None
    ) -> Response:
        r = await self._http.request(
            method.upper(), self.base_url + path, params=_clean(params), json=json, headers=self._headers()
        )
        return _response(r)

    async def get(self, path: str, **params: Any) -> Any:
        return (await self.request("GET", path, params=params)).data

    async def endpoints(self, refresh: bool = False) -> List[Endpoint]:
        if self._endpoints is None or refresh:
            self._endpoints = self._index(await self.get("/v1/utility/endpoints"))
        return list({ep.id: ep for ep in self._endpoints.values()}.values())

    async def endpoint(self, endpoint_id: str) -> Endpoint:
        if self._endpoints is None:
            await self.endpoints()
        return self._lookup(endpoint_id)

    async def call_raw(self, endpoint_id: str, params: Optional[Mapping[str, Any]] = None) -> Response:
        method, path, query, body = _build_request(await self.endpoint(endpoint_id), params or {})
        return await self.request(method, path, params=query, json=body)

    async def call(self, endpoint_id: str, **params: Any) -> Any:
        return (await self.call_raw(endpoint_id, params)).data

    async def platforms(self) -> Any:
        return await self.get("/v1/platforms")

    async def find(self, task: str, platform: Optional[str] = None) -> Any:
        return await self.get("/v1/utility/find", task=task, platform=platform)

    async def resolve(self, input: str) -> Any:
        return await self.get("/v1/utility/resolve", input=input)

    async def plan(self, task: str) -> Any:
        return await self.get("/v1/utility/plan", task=task)
