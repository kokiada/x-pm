"""x-pm の DI コンテナ。ベースの ``Container`` を継承し、xpm 側の設定と
サービスを差し込んでいくための器。

現段階（P0 作業 1）では設定の差し替えだけ。DB 実装（2.5.1）・
スケジューラ（04）・鍵管理（2.5.2）は後の作業でここに足す。
"""

from __future__ import annotations

from pathlib import Path

from src.core.container import Container

from . import config


class XpmContainer(Container):
    """ベースの Container + x-pm の設定。

    ベースのサービス（profile_manager / browser_launcher /
    proxy_service）は当面そのまま継承する。DB 版の ProfileManager への
    差し替えは 2.5.1 で行う。
    """

    def __init__(self, home: Path | None = None) -> None:
        self.home = home or config.HOME
        super().__init__()
