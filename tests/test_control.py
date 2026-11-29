import asyncio

import pytest

from src.services.browser.control import ControlError, PageController, _check_url, serve


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("example.com", "https://example.com"),
        ("http://a.vn/x", "http://a.vn/x"),
        ("about:blank", "about:blank"),
        ("localhost:8080/x", "https://localhost:8080/x"),
    ],
)
def test_allowed_urls(url, expected):
    assert _check_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "file:///C:/Windows/win.ini",
        "view-source:https://a.com",
        "javascript:alert(1)",
        "chrome://x",
        "about:config",
        "about:logins",
        "data:text/html,<script>alert(1)</script>",
    ],
)
def test_blocked_urls(url):
    with pytest.raises(ControlError):
        _check_url(url)


class FakePage:
    def __init__(self, url="about:blank"):
        self.url = url
        self.closed = False

    def is_closed(self):
        return self.closed

    async def title(self):
        return "T"

    async def goto(self, url, wait_until="load"):
        self.url = url

    async def close(self):
        self.closed = True

    async def bring_to_front(self):
        pass


class FakeContext:
    def __init__(self, n=1):
        self.pages = [FakePage(f"https://p{i}.test/") for i in range(n)]

    async def new_page(self):
        page = FakePage()
        self.pages.append(page)
        return page


def run(coro):
    return asyncio.run(coro)


def test_dispatch_rejects_unknown_action_and_bad_params():
    c = PageController(FakeContext())
    with pytest.raises(ControlError, match="Unknown action"):
        run(c.dispatch("rm_rf", {}))
    with pytest.raises(ControlError, match="Invalid parameters"):
        run(c.dispatch("navigate", {"nope": 1}))


def test_navigate_uses_active_tab():
    ctx = FakeContext(2)
    c = PageController(ctx)
    result = run(c.dispatch("navigate", {"url": "example.com"}))
    assert result == {"url": "https://example.com", "title": "T"}
    assert ctx.pages[-1].url == "https://example.com"


def test_tabs_select_and_close():
    ctx = FakeContext(2)
    c = PageController(ctx)
    tabs = run(c.dispatch("tab_select", {"index": 0}))["tabs"]
    assert [t["active"] for t in tabs] == [True, False]
    tabs = run(c.dispatch("tab_close", {"index": 0}))["tabs"]
    assert [t["url"] for t in tabs] == ["https://p1.test/"]
    with pytest.raises(ControlError, match="last tab"):
        run(c.dispatch("tab_close", {"index": 0}))
    with pytest.raises(ControlError, match="No tab"):
        run(c.dispatch("tab_select", {"index": 5}))


# ---------------------------------------------------------------------------
# Percent-encoded scheme bypass (fix 3)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "%66ile:///C:/Windows/win.ini",  # decodes to file:///...
        "java%73cript:alert(1)",  # decodes to javascript:...
        "%76iew-source:https://a.com",  # decodes to view-source:...
    ],
)
def test_percent_encoded_blocked_schemes(url):
    """Percent-encoded disallowed schemes must be caught before scheme detection."""
    with pytest.raises(ControlError):
        _check_url(url)


@pytest.mark.parametrize("url", ["[", "[]", "[::1", "http://[::1"])
def test_malformed_url_is_a_control_error(url):
    with pytest.raises(ControlError):
        _check_url(url)


# --- B-01: 登録アクション --------------------------------------------------------


class XActions:
    def __init__(self):
        self.calls = []

    def post(self, text: str) -> dict:
        self.calls.append(("post", text))
        return {"posted": text}

    async def health(self) -> dict:
        return {"ok": True}


def test_registered_actions_dispatch_sync_and_async():
    c = PageController(FakeContext())
    actions = XActions()
    c.register_actions("x", actions)
    assert run(c.dispatch("x.post", {"text": "hi"})) == {"posted": "hi"}
    assert run(c.dispatch("x.health", {})) == {"ok": True}
    assert actions.calls == [("post", "hi")]


def test_registered_actions_unknown_prefix_method_and_private():
    c = PageController(FakeContext())
    c.register_actions("x", XActions())
    with pytest.raises(ControlError, match="Unknown action"):
        run(c.dispatch("x.nope", {}))
    with pytest.raises(ControlError, match="Unknown action"):
        run(c.dispatch("y.post", {"text": "hi"}))
    with pytest.raises(ControlError, match="Unknown action"):
        run(c.dispatch("x._private", {}))


def test_registered_actions_bad_params_and_prefix():
    c = PageController(FakeContext())
    c.register_actions("x", XActions())
    with pytest.raises(ControlError, match="Invalid parameters"):
        run(c.dispatch("x.post", {"nope": 1}))
    with pytest.raises(ControlError):
        c.register_actions("bad.prefix", XActions())
    with pytest.raises(ControlError):
        c.register_actions("", XActions())


def test_builtin_actions_are_not_shadowed_by_registered():
    c = PageController(FakeContext())
    c.register_actions("x", XActions())
    result = run(c.dispatch("navigate", {"url": "https://example.com"}))
    assert result["url"] == "https://example.com"


def test_serve_calls_on_controller():
    seen = []

    async def main():
        runner, port, token = await serve(FakeContext(), on_controller=seen.append)
        await runner.cleanup()
        return port, token

    port, token = run(main())
    assert len(seen) == 1
    assert isinstance(seen[0], PageController)
    assert port > 0 and token
