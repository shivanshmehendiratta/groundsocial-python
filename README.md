# groundsocial-python

A small Python client for the [Groundsocial](https://groundsocial.dev) API. One key and one credit balance give you
public posts, comments, profiles and search results from 80+ platforms (Reddit, X, TikTok, Instagram, YouTube,
LinkedIn, Hacker News, GitHub, Google, Amazon and more) as JSON, in each platform's own shape.

```bash
pip install groundsocial
```

Get a key at [groundsocial.dev](https://groundsocial.dev/app/sign-in?new=1) (100 free credits, no card) and export it:

```bash
export GROUNDSOCIAL_API_KEY=gs_live_...
```

## Usage

Every endpoint has an id like `reddit.search.posts` (or the tool name `reddit_search_posts`). Call it with its
inputs as keyword arguments:

```python
from groundsocial import Groundsocial

gs = Groundsocial()  # reads GROUNDSOCIAL_API_KEY

posts = gs.call("reddit.search.posts", q="mcp server", sort="top", t="week", limit=10)
for child in posts["data"]["children"]:
    print(child["data"]["score"], child["data"]["title"])

video = gs.call("youtube.video.transcript", id="dQw4w9WgXcQ")
stories = gs.call("hackernews.stories.get", feed="top", limit=5)
```

Path inputs (`{name}` in the path) are filled in for you. Other inputs go in the query string for GET endpoints and
in the JSON body for POST endpoints.

### Finding the right endpoint

These helpers are free and need no key:

```python
gs.find("tiktok comments on a video")  # ranked endpoints for a task
gs.resolve("https://x.com/jack/status/20")  # which endpoint reads this URL, with its inputs
gs.plan("compare two subreddits")  # a chain of calls with a cost estimate
gs.endpoints()  # every endpoint: id, method, path, credits
gs.platforms()  # every platform and its status
```

### Credits and request ids

`call_raw` returns the metering headers too:

```python
r = gs.call_raw("x.user.get", {"username": "jack"})
r.data, r.credits_charged, r.credits_remaining, r.request_id
```

### Errors

Errors raise `GroundsocialError` with the API's `code`, `message`, `hint`, `retryable` and `request_id`. Failed
calls are refunded. Codes are listed at <https://groundsocial.dev/docs/errors>.

```python
from groundsocial import GroundsocialError

try:
    gs.call("reddit.user.get", name="this-user-does-not-exist-123")
except GroundsocialError as e:
    print(e.code, e.hint, e.retryable)
```

### Async

```python
from groundsocial import AsyncGroundsocial

async with AsyncGroundsocial() as gs:
    data = await gs.call("bluesky.search.posts", q="python")
```

## Framework integrations

- LangChain: [langchain-groundsocial](https://github.com/shivanshmehendiratta/groundsocial-langchain)
- More (LlamaIndex, CrewAI, Vercel AI SDK, OpenAI Agents SDK, Mastra, n8n):
  [groundsocial-examples](https://github.com/shivanshmehendiratta/groundsocial-examples)
- Any MCP client: `https://api.groundsocial.dev/mcp` ([docs](https://groundsocial.dev/docs/mcp))

## Development

```bash
pip install -e '.[test]'
pytest                                   # unit tests, plus live tests when GROUNDSOCIAL_API_KEY is set
```

## License

MIT
