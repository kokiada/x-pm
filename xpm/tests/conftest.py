"""xpm/tests 用の隔離。

ベースの ``src.core.config`` は ``profiles.json`` / ``camoufox_data`` /
``logs`` を**相対パス**で持ち、ベースのテストは ``chdir(tmp_path)`` で
隔離する前提になっている。そのためここでは環境変数で絶対パスを押し付け
ず、同じ流儀でテストごとに作業ディレクトリを tmp_path へ移す。
"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _isolated_workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("XPM_HOME", str(tmp_path))
    yield
