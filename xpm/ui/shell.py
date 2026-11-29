"""x-pm の最小シェル画面（P0 作業 1）。

ベースの ``src.ui.app.App`` は使わず、xpm 側の独立したシェルとして作る。
現段階ではウィンドウタイトルと「準備中」の表示だけ。各画面は後の
フェーズで ``xpm/ui/pages/`` に足していく。
"""

from __future__ import annotations

import flet as ft

from src.core.strings import get_string

from .. import config

SHELL_TITLE = config.APP_NAME
SHELL_PLACEHOLDER = "x-pm（準備中）"

DEFAULT_WIDTH = 1100
DEFAULT_HEIGHT = 700


class Shell:
    """Flet の最小シェル。``run()`` がウィンドウを開く。"""

    def __init__(self, container: object | None = None) -> None:
        self.container = container
        self.page: ft.Page | None = None

    def run(self) -> None:
        ft.run(self._main)

    def _main(self, page: ft.Page) -> None:
        self.build(page)

    def build(self, page: ft.Page) -> ft.Page:
        """ページを構成する。ウィンドウを開かずにテストできるよう、
        ``run()`` の中身はここに寄せてある。"""
        self.page = page
        page.title = SHELL_TITLE
        page.window.width = DEFAULT_WIDTH
        page.window.height = DEFAULT_HEIGHT
        page.controls.clear()
        page.add(
            ft.Column(
                expand=True,
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(SHELL_TITLE, size=28, weight=ft.FontWeight.BOLD),
                    # B-04: 言語切替が目に見えるよう、副題は文字列辞書から取る。
                    ft.Text(get_string("app_subtitle"), size=14),
                    ft.Text(SHELL_PLACEHOLDER, size=14),
                ],
            )
        )
        return page
