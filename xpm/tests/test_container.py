"""XpmContainer のテスト。"""

from __future__ import annotations

from pathlib import Path

from xpm.container import XpmContainer


def test_container_keeps_home(tmp_path):
    container = XpmContainer(tmp_path)
    assert container.home == tmp_path


def test_container_home_is_path(tmp_path):
    container = XpmContainer(tmp_path)
    assert isinstance(container.home, Path)


def test_container_inherits_base_services(tmp_path):
    """ベースのサービスがそのまま取れること（差し替えは 2.5.1 で行う）。"""
    container = XpmContainer(tmp_path)
    assert container.profile_manager is not None
    assert container.browser_launcher is not None
    assert container.proxy_service is not None
    # 同じインスタンスが返る（Container._get の一度だけ構築）。
    assert container.profile_manager is container.profile_manager
