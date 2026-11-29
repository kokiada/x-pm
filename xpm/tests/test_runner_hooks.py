"""xpm.runner_hooks のテスト（B-03 の xpm 側）。"""

from __future__ import annotations

from xpm.runner_hooks import extend, register_actions


def test_extend_is_identity():
    config = {"headless": False, "proxy": {"server": "http://x:1"}}
    assert extend("/tmp/p", config) is config


def test_register_actions_is_noop_for_now():
    class _Controller:
        def __init__(self):
            self.registered = []

        def register_actions(self, prefix, obj):
            self.registered.append((prefix, obj))

    controller = _Controller()
    register_actions(controller)
    assert controller.registered == []
