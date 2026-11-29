"""xpm.config のテスト。"""

from __future__ import annotations

import importlib
import os
from pathlib import Path

import pytest

from xpm import config


@pytest.fixture()
def _reload_config(monkeypatch):
    """各テストのあとで環境変数と config モジュールを元に戻す。"""
    saved = dict(os.environ)
    yield monkeypatch
    os.environ.clear()
    os.environ.update(saved)
    importlib.reload(config)


def test_default_api_port(_reload_config, monkeypatch):
    monkeypatch.delenv("XPM_API_PORT", raising=False)
    importlib.reload(config)
    assert config.API_PORT == 39200
    assert config.API_HOST == "127.0.0.1"


def test_api_port_env_override(_reload_config, monkeypatch):
    monkeypatch.setenv("XPM_API_PORT", "39201")
    importlib.reload(config)
    assert config.API_PORT == 39201


@pytest.mark.skipif(os.name == "nt", reason="Windows では LOCALAPPDATA 側の既定になる")
def test_default_home_linux(_reload_config, monkeypatch):
    monkeypatch.delenv("XPM_HOME", raising=False)
    importlib.reload(config)
    assert Path.home() / ".local" / "share" / "x-pm" == config.HOME


@pytest.mark.skipif(os.name != "nt", reason="Windows 専用の既定パス")
def test_default_home_windows(_reload_config, monkeypatch, tmp_path):
    monkeypatch.delenv("XPM_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    importlib.reload(config)
    assert tmp_path / "x-pm" == config.HOME


def test_home_env_override(_reload_config, monkeypatch, tmp_path):
    monkeypatch.setenv("XPM_HOME", str(tmp_path))
    importlib.reload(config)
    assert tmp_path == config.HOME


def test_home_env_relative_rejected(_reload_config, monkeypatch):
    monkeypatch.setenv("XPM_HOME", "relative/path")
    with pytest.raises(ValueError, match="絶対パス"):
        importlib.reload(config)


def test_apply_environment(_reload_config, monkeypatch, tmp_path):
    monkeypatch.setenv("XPM_HOME", str(tmp_path))
    importlib.reload(config)
    home = config.apply_environment()
    assert home == tmp_path
    assert os.environ["FOXPROFILE_DATA_DIR"] == str(tmp_path / "camoufox_data")
    assert os.environ["FOXPROFILE_PROFILES_FILE"] == str(tmp_path / "profiles.json")
    assert os.environ["FOXPROFILE_LOG_DIR"] == str(tmp_path / "logs")
    assert os.environ["FOXPROFILE_API_PORT"] == "39200"


def test_default_language_ja(_reload_config, monkeypatch):
    monkeypatch.delenv("XPM_LANG", raising=False)
    importlib.reload(config)
    assert config.LANGUAGE == "ja"


def test_language_env_override(_reload_config, monkeypatch):
    monkeypatch.setenv("XPM_LANG", "en")
    importlib.reload(config)
    assert config.LANGUAGE == "en"


def test_apply_environment_sets_language(_reload_config, monkeypatch, tmp_path):
    monkeypatch.setenv("XPM_HOME", str(tmp_path))
    monkeypatch.setenv("XPM_LANG", "en")
    importlib.reload(config)
    config.apply_environment()
    assert os.environ["FOXPROFILE_LANG"] == "en"
