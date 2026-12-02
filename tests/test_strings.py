import ast
import pathlib
import re

import flet as ft

import src.core.strings as strings_mod
from src.core.strings import STRINGS, get_string, set_language

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"


def test_languages_have_same_keys():
    assert set(STRINGS["vi"]) == set(STRINGS["en"])


def test_placeholders_match_between_languages():
    field = re.compile(r"{(\w+)}")
    for key, en in STRINGS["en"].items():
        assert set(field.findall(en)) == set(field.findall(STRINGS["vi"][key])), key


def test_every_used_key_exists():
    used = set()
    for path in SRC.rglob("*.py"):
        used |= set(re.findall(r'get_string\(\s*"(\w+)"', path.read_text(encoding="utf-8")))
    missing = used - set(STRINGS["en"])
    assert not missing, f"get_string keys missing from STRINGS: {sorted(missing)}"


# --- B-04: 日本語辞書 ------------------------------------------------------------


def test_ja_has_same_keys_as_en():
    assert set(STRINGS["ja"]) == set(STRINGS["en"])


def test_ja_placeholders_match_en():
    field = re.compile(r"{(\w+)}")
    for key, en in STRINGS["en"].items():
        assert set(field.findall(en)) == set(field.findall(STRINGS["ja"][key])), key


def test_get_string_uses_ja_and_falls_back_to_en(monkeypatch):
    set_language("ja")
    try:
        assert get_string("app_subtitle") == STRINGS["ja"]["app_subtitle"]
        assert get_string("launch") == STRINGS["ja"]["launch"]
    finally:
        set_language("en")
    # ja に無いキーは英語へフォールバックする
    monkeypatch.setitem(STRINGS, "ja", {"app_name": "x-pm"})
    set_language("ja")
    try:
        assert get_string("filter_all") == STRINGS["en"]["filter_all"]
        assert get_string("app_name") == "x-pm"
    finally:
        set_language("en")
    assert strings_mod.current_language() == "en"


# --- 2.7.3: 日本語化 ------------------------------------------------------------
# 監査結果（2026-12-03）：src/ui の表示文字列は get_string 経由がほぼ完了済みで、
# 残っていたのは (1) 言語切替に日本語の選択肢が無いこと、(2) デバイス表示の
# "CPU" のハードコード、の2件だけ。以下で両方を固定する。

UI_ROOTS = [
    pathlib.Path(__file__).resolve().parents[1] / "src" / "ui",
    pathlib.Path(__file__).resolve().parents[1] / "xpm" / "ui",
]

# 監査の対象外：辞書そのもの（日本語訳の置き場所）。
AUDIT_SKIP_FILES = {"strings_ja.py"}

# 表示文言ではないことが自明な文字列（固有名詞・フォント名・ログ出力）。
AUDIT_ALLOWLIST = {
    "Tiếng Việt",
    "English",
    "Be Vietnam Pro",
    "Be Vietnam Pro Medium",
    "Be Vietnam Pro SemiBold",
    "Be Vietnam Pro Bold",
    "JetBrains Mono",
    "Error updating UI: %s",
    "Error in UI reconcile loop: %s",
}


def _iter_display_candidates(path: pathlib.Path):
    """docstring を除く文字列定数のうち、表示文言らしいものを列挙する。"""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstring_nodes: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                docstring_nodes.add(id(body[0].value))
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        if id(node) in docstring_nodes:
            continue
        s = node.value
        if s in AUDIT_ALLOWLIST:
            continue
        if " " not in s or len(re.findall(r"[A-Za-z]", s)) < 2:
            continue
        if "://" in s or "/" in s:
            continue
        yield node.lineno, s


def test_no_hardcoded_display_strings_in_ui():
    violations = []
    for root in UI_ROOTS:
        for path in sorted(root.rglob("*.py")):
            if path.name in AUDIT_SKIP_FILES:
                continue
            for lineno, s in _iter_display_candidates(path):
                violations.append(f"{path.relative_to(path.parents[2])}:{lineno}: {s!r}")
    assert not violations, "ハードコードされた表示文字列が残っている:\n" + "\n".join(violations)


def test_language_switch_offers_japanese():
    from src.ui.components.sidebar import _language_switch

    switch = _language_switch("ja", None)
    labels = []

    def collect(control):
        if isinstance(control, ft.Text) and isinstance(control.value, str):
            labels.append(control.value)
        for child in getattr(control, "controls", []) or []:
            collect(child)
        content = getattr(control, "content", None)
        if content is not None:
            collect(content)

    collect(switch)
    assert "日本語" in labels
    assert {"日本語", "Tiếng Việt", "English"} <= set(labels)


def test_device_cores_is_localized(monkeypatch):
    for code, expected in (("en", "8 cores"), ("ja", "8コア"), ("vi", "8 CPU")):
        set_language(code)
        try:
            assert get_string("device_cores", count=8) == expected
        finally:
            set_language("en")
