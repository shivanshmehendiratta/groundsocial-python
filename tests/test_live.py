"""Tests against the real API. They spend a few credits and run only when GROUNDSOCIAL_API_KEY is set."""

import os

import pytest

from groundsocial import AsyncGroundsocial, Groundsocial, GroundsocialError

pytestmark = pytest.mark.live
needs_key = pytest.mark.skipif(
    not os.environ.get("GROUNDSOCIAL_API_KEY"), reason="GROUNDSOCIAL_API_KEY not set"
)


def test_platforms_and_find_are_free():
    gs = Groundsocial(api_key="")
    gs.api_key = None
    assert len(gs.endpoints()) > 100
    assert gs.endpoint("reddit_search_posts").path == "/v1/reddit/search/posts"
    found = gs.find("search reddit posts")
    assert found["results"], found


def test_no_key_gives_structured_error():
    gs = Groundsocial(api_key="")
    gs.api_key = None
    with pytest.raises(GroundsocialError) as e:
        gs.call("reddit.subreddit.get", name="python")
    assert e.value.status in (401, 402)
    assert e.value.code


@needs_key
def test_call_get_endpoint():
    with Groundsocial() as gs:
        r = gs.call_raw("hackernews.stories.get", {"feed": "top", "limit": 3})
        assert r.status_code == 200
        assert len(r.data["items"]) == 3
        assert r.credits_charged is not None and r.request_id


@needs_key
def test_call_with_path_param():
    with Groundsocial() as gs:
        sub = gs.call("reddit.subreddit.get", name="python")
        assert "python" in str(sub).lower()


@needs_key
async def test_async_call():
    async with AsyncGroundsocial() as gs:
        data = await gs.call("hackernews_stories_get", feed="new", limit=2)
        assert len(data["items"]) == 2
