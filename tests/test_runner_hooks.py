"""B-03: runner の xpm フック（launch_config 拡張と x.* アクション登録）。"""

from __future__ import annotations

import sys
import types

from src.services.browser import runner


def _fake_hooks(monkeypatch, extend=None, register=None):
    """sys.modules に偽の xpm.runner_hooks を差し込む。"""
    mod = types.ModuleType("xpm.runner_hooks")
    if extend is not None:
        mod.extend = extend
    if register is not None:
        mod.register_actions = register
    monkeypatch.setitem(sys.modules, "xpm.runner_hooks", mod)
    return mod


def test_extend_is_noop_without_xpm_hooks(monkeypatch):
    monkeypatch.delenv("XPM_HOOKS", raising=False)
    config = {"headless": False}
    assert runner._extend_launch_config("/tmp/p", config) is config


def test_extend_calls_hook_when_enabled(monkeypatch):
    monkeypatch.setenv("XPM_HOOKS", "1")
    seen = {}

    def extend(profile_dir, cfg):
        seen["dir"] = profile_dir
        return {**cfg, "block_images": True}

    _fake_hooks(monkeypatch, extend=extend)
    out = runner._extend_launch_config("/tmp/p", {"headless": False})
    assert out["block_images"] is True
    assert seen["dir"] == "/tmp/p"


def test_extend_failure_keeps_original_config(monkeypatch):
    monkeypatch.setenv("XPM_HOOKS", "1")

    def boom(*args):
        raise RuntimeError("hook broke")

    _fake_hooks(monkeypatch, extend=boom)
    config = {"headless": False}
    assert runner._extend_launch_config("/tmp/p", config) is config


def test_extend_import_error_keeps_config(monkeypatch):
    monkeypatch.setenv("XPM_HOOKS", "1")
    _fake_hooks(monkeypatch)  # extend 属性なし -> ImportError 相当
    config = {"headless": False}
    assert runner._extend_launch_config("/tmp/p", config) is config


def test_real_hooks_are_identity(monkeypatch, tmp_path):
    monkeypatch.setenv("XPM_HOOKS", "1")
    config = {"headless": False}
    assert runner._extend_launch_config(str(tmp_path), config) is config
    runner._register_xpm_actions(object())  # 例外を出さないこと


def test_register_actions_calls_hook_when_enabled(monkeypatch):
    monkeypatch.setenv("XPM_HOOKS", "1")
    seen = []
    _fake_hooks(monkeypatch, register=lambda c: seen.append(c))
    controller = object()
    runner._register_xpm_actions(controller)
    assert seen == [controller]


def test_register_actions_noop_without_flag(monkeypatch):
    monkeypatch.delenv("XPM_HOOKS", raising=False)
    seen = []
    _fake_hooks(monkeypatch, register=lambda c: seen.append(c))
    runner._register_xpm_actions(object())
    assert seen == []


def test_register_actions_failure_is_swallowed(monkeypatch):
    monkeypatch.setenv("XPM_HOOKS", "1")

    def boom(controller):
        raise RuntimeError("registration broke")

    _fake_hooks(monkeypatch, register=boom)
    runner._register_xpm_actions(object())  # 例外を出さないこと
