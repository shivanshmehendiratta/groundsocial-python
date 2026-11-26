import json

import httpx
import pytest

from groundsocial import AsyncGroundsocial, Groundsocial, GroundsocialError

ENDPOINTS = {
    "endpoints": [
        {
            "id": "reddit.subreddit.get",
            "tool": "reddit_subreddit_get",
            "platform": "reddit",
            "method": "GET",
            "path": "/v1/reddit/subreddits/{name}",
            "inputs": ["name*"],
        },
        {
            "id": "reddit.subreddit.batch",
            "tool": "reddit_subreddit_batch",
            "platform": "reddit",
            "method": "POST",
            "path": "/v1/reddit/subreddits/batch",
            "inputs": ["names*"],
        },
    ]
}


def handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/v1/utility/endpoints":
        return httpx.Response(200, json=ENDPOINTS)
    if request.url.raw_path == b"/v1/reddit/subreddits/a%2Fb":
        return httpx.Response(200, json={"escaped": True})
    if request.url.path.startswith("/v1/reddit/subreddits/") and request.method == "GET":
        return httpx.Response(
            200,
            json={
                "path": request.url.path,
                "query": dict(request.url.params),
                "auth": request.headers.get("authorization"),
            },
            headers={"x-credits-charged": "1", "x-credits-remaining": "99", "x-request-id": "req_1"},
        )
    if request.url.path == "/v1/reddit/subreddits/batch":
        return httpx.Response(200, json={"body": json.loads(request.content)})
    return httpx.Response(
        402,
        json={
            "error": {
                "code": "insufficient_credits",
                "message": "Out of credits.",
                "hint": "Top up.",
                "retryable": False,
                "request_id": "req_2",
            }
        },
    )


def client() -> Groundsocial:
    return Groundsocial("gs_live_test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_get_by_id_and_tool_name():
    gs = client()
    r = gs.call_raw("reddit.subreddit.get", {"name": "python", "include_rules": True, "skip": None})
    assert r.data["path"] == "/v1/reddit/subreddits/python"
    assert r.data["query"] == {"include_rules": "true"}
    assert r.data["auth"] == "Bearer gs_live_test"
    assert (r.credits_charged, r.credits_remaining, r.request_id) == (1, 99, "req_1")
    assert gs.call("reddit_subreddit_get", name="python")["path"] == "/v1/reddit/subreddits/python"


def test_path_params_are_escaped():
    assert client().call("reddit.subreddit.get", name="a/b") == {"escaped": True}


def test_post_sends_json_body():
    assert client().call("reddit.subreddit.batch", names=["python", "rust"]) == {
        "body": {"names": ["python", "rust"]}
    }


def test_missing_path_param():
    with pytest.raises(GroundsocialError) as e:
        client().call("reddit.subreddit.get")
    assert e.value.code == "invalid_request" and "name" in e.value.hint


def test_unknown_endpoint():
    with pytest.raises(GroundsocialError) as e:
        client().call("nope.nope")
    assert e.value.code == "unknown_endpoint"


def test_error_body_is_parsed():
    with pytest.raises(GroundsocialError) as e:
        client().get("/v1/other")
    err = e.value
    assert (err.code, err.status, err.hint, err.request_id, err.retryable) == (
        "insufficient_credits",
        402,
        "Top up.",
        "req_2",
        False,
    )
    assert err.to_dict()["code"] == "insufficient_credits"


async def test_async_client():
    gs = AsyncGroundsocial("k", http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    data = await gs.call("reddit.subreddit.get", name="python")
    assert data["path"] == "/v1/reddit/subreddits/python"
    await gs.aclose()


def test_reads_env(monkeypatch):
    monkeypatch.setenv("GROUNDSOCIAL_API_KEY", "from_env")
    assert Groundsocial().api_key == "from_env"
