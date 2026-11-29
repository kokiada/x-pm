"""x-pm の起動（``python -m xpm``）。

起動シーケンス（docs/03-features/03-features-P0.md §1.1）のうち、P0 作業 1
で実装するのはここまで：

1. XPM_HOME を決める（環境変数 XPM_HOME / 既定 %LOCALAPPDATA%\\x-pm）
2. XPM_HOME を作り、そこへ chdir してベース用の環境変数を設定する
3. XpmContainer を作る
4. Flet のシェル画面を開く

ベースは環境変数を import 時に読むため、``XpmContainer`` や ``Shell`` の
import は ``apply_environment()`` の**後**にする（下の main() 内で遅延
import している）。

TODO: 単一インスタンス（Global\\x-pm-<SID> ミューテックス）は Windows
専用のため、Windows 実機での起動確認（WBS 1.5.4/2.7.1）のときに実装する。
TODO: DB の open/migrate、KeyStore、API サーバ、スケジューラ、トレイは
後の P0 作業（2.5.1/2.5.2/2.7.2）でこのファイルに足す。
"""

from __future__ import annotations

import os
import sys

# リポジトリ直下から `python -m xpm` したとき以外でも動くよう、ルートを
# sys.path に足す（ベースの src/main.py と同じ流儀）。
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xpm import config  # noqa: E402  (sys.path 調整のあとで import する)


def main() -> None:
    home = config.apply_environment()
    home.mkdir(parents=True, exist_ok=True)
    os.chdir(home)

    # ベースの config は import 時に環境変数を読むので、ここより後で import する。
    from xpm.container import XpmContainer
    from xpm.ui.shell import Shell

    container = XpmContainer(home)
    Shell(container).run()


if __name__ == "__main__":
    main()
