"""xpm 側の runner 起動フック（B-03）。

ベースの runner は環境変数 ``XPM_HOOKS=1`` のときだけこのモジュールを呼ぶ。
xpm が無くてもベースの起動は壊れない（runner 側で例外を飲む）。

- :func:`extend`: ``launch_config`` の拡張（アドオン、prefs、uBO の除外、
  画像ブロックなど）。今は恒等実装で、後続の P0/P1 作業で中身を足す。
- :func:`register_actions`: ``PageController`` への ``x.*`` アクション登録。
  X 操作層（xpm/xdriver/actions）ができたらここで登録する。
"""

from __future__ import annotations

from typing import Any


def extend(profile_dir: str, launch_config: dict[str, Any]) -> dict[str, Any]:
    """Extend the Camoufox launch config for this profile.

    Returns the (possibly modified) config. Must not raise for unknown keys.
    """
    return launch_config


def register_actions(controller: Any) -> None:
    """Register ``x.*`` actions on the runner's PageController.

    No actions exist yet; the X action layer registers them here once it
    lands (``controller.register_actions("x", handler)``).
    """
    return None
