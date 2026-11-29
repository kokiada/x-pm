"""Shell（最小シェル画面）のテスト。ウィンドウは開かない。"""

from __future__ import annotations

import flet as ft

from xpm.ui.shell import DEFAULT_HEIGHT, DEFAULT_WIDTH, SHELL_PLACEHOLDER, SHELL_TITLE, Shell


class _FakeWindow:
    def __init__(self) -> None:
        self.width: int | None = None
        self.height: int | None = None


class _FakePage:
    """ft.Page の最小の代用品。build() が触る属性だけ持つ。"""

    def __init__(self) -> None:
        self.title: str | None = None
        self.window = _FakeWindow()
        self.controls: list = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)


def _texts(control) -> list[str]:
    """コントロールツリーから Text の文字列を集める。"""
    found: list[str] = []
    if isinstance(control, ft.Text):
        found.append(control.value or "")
    for child in getattr(control, "controls", []) or []:
        found.extend(_texts(child))
    return found


def test_shell_build_sets_title_and_placeholder():
    page = _FakePage()
    Shell().build(page)  # type: ignore[arg-type]
    assert page.title == SHELL_TITLE == "x-pm"
    assert page.window.width == DEFAULT_WIDTH
    assert page.window.height == DEFAULT_HEIGHT
    assert len(page.controls) == 1
    texts = _texts(page.controls[0])
    assert "x-pm" in texts
    assert SHELL_PLACEHOLDER in texts


def test_shell_build_is_idempotent():
    page = _FakePage()
    shell = Shell()
    shell.build(page)  # type: ignore[arg-type]
    shell.build(page)  # type: ignore[arg-type]
    # 再構築してもコントロールは 1 個のまま（古いものが残らない）。
    assert len(page.controls) == 1
    assert shell.page is page


def test_shell_subtitle_follows_language():
    from src.core.strings import set_language

    page = _FakePage()
    set_language("ja")
    try:
        Shell().build(page)  # type: ignore[arg-type]
    finally:
        set_language("en")
    texts = _texts(page.controls[0])
    assert "アンチディテクト・プロファイル管理" in texts


def test_shell_subtitle_english_when_language_is_en():
    from src.core.strings import set_language

    set_language("en")
    page = _FakePage()
    Shell().build(page)  # type: ignore[arg-type]
    texts = _texts(page.controls[0])
    assert "Anti-detect profile manager" in texts
