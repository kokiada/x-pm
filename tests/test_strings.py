import pathlib
import re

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
