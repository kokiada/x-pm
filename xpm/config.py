"""x-pm の設定（ベースの ``src.core.config`` の上位レイヤ）.

利用者向けの環境変数は ``XPM_*``。ベースが読む ``FOXPROFILE_*`` には
:func:`apply_environment` が解決済みの値を書き込む。ベースのモジュールは
環境変数を import 時に読むため、``apply_environment`` は ``src.*`` を
import する**前**に呼ばなければならない（``xpm.__main__`` を参照）。
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "x-pm"
APP_PACKAGE = "xpm"

# 決定 D-15: ローカル API の既定ポートは 39200（ベース既定 8000 と衝突しにくい値）。
API_HOST = os.environ.get("XPM_API_HOST", "127.0.0.1")
API_PORT = int(os.environ.get("XPM_API_PORT", "39200"))

# UI 言語。既定は日本語（B-04 / WBS 2.7.3）。XPM_LANG=en で英語に戻せる。
LANGUAGE = os.environ.get("XPM_LANG", "ja")


def _default_home() -> Path:
    """XPM_HOME の既定値。Windows は %LOCALAPPDATA%\\x-pm、それ以外は開発用に
    ~/.local/share/x-pm。"""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if os.name == "nt" and local_app_data:
        return Path(local_app_data) / APP_NAME
    return Path.home() / ".local" / "share" / APP_NAME


def resolve_home() -> Path:
    """環境変数 XPM_HOME があればそれを、なければ既定を使う。絶対パスで返す。"""
    raw = os.environ.get("XPM_HOME")
    if raw:
        home = Path(raw).expanduser()
        if not home.is_absolute():
            raise ValueError(f"XPM_HOME は絶対パスで指定してください: {raw!r}")
        return home
    return _default_home()


# import 時に一度だけ解決する（ベースの src.core.config と同じ流儀）。
HOME = resolve_home()


def data_dir(home: Path | None = None) -> Path:
    """ブラウザのプロファイルデータを置く場所（FOXPROFILE_DATA_DIR）。"""
    return (home or HOME) / "camoufox_data"


def profiles_file(home: Path | None = None) -> Path:
    """ベース互換のプロファイル一覧ミラー（FOXPROFILE_PROFILES_FILE）。"""
    return (home or HOME) / "profiles.json"


def log_dir(home: Path | None = None) -> Path:
    """ログ置き場（FOXPROFILE_LOG_DIR）。"""
    return (home or HOME) / "logs"


def apply_environment(home: Path | None = None) -> Path:
    """解決済みの設定をベース用の環境変数へ書き込む。

    ``src.*`` を import する前に呼ぶこと。戻り値は使う XPM_HOME。
    """
    resolved = home or HOME
    os.environ["FOXPROFILE_DATA_DIR"] = str(data_dir(resolved))
    os.environ["FOXPROFILE_PROFILES_FILE"] = str(profiles_file(resolved))
    os.environ["FOXPROFILE_LOG_DIR"] = str(log_dir(resolved))
    os.environ["FOXPROFILE_API_HOST"] = API_HOST
    os.environ["FOXPROFILE_API_PORT"] = str(API_PORT)
    os.environ["FOXPROFILE_LANG"] = LANGUAGE
    return resolved
