from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest


SRC = Path(__file__).resolve().parents[2]
TESTS = SRC.parent / "tests"
MOBILE_APP = Path(__file__).resolve().parents[1] / "app"
for path in (str(TESTS), str(SRC), str(MOBILE_APP)):
    if path not in sys.path:
        sys.path.insert(0, path)


def test_pass2_setting_is_visible_as_switch_and_defaults_to_on():
    from glossarion_mobile.ui.settings.model import tile_kind
    from glossarion_mobile.ui.settings.schema_access import SchemaAccess

    key = "glossary_dedupe_translations"
    schema = SchemaAccess()
    spec = schema.spec(key)

    assert spec is not None
    assert str(getattr(spec, "type", "")).lower() == "bool"
    assert tile_kind(spec) == "switch"
    assert schema.effective_default(key) is True
    assert schema.coerce(key, False) is False
    assert schema.coerce(key, "false") is False
    section = schema.section_for_key(key)
    assert section is not None
    assert section.id == "translation_defaults"
    assert key in section.keys


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({}, "1"),
        ({"glossary_dedupe_translations": True}, "1"),
        ({"glossary_dedupe_translations": False}, "0"),
        ({"glossary_dedupe_translations": "false"}, "0"),
    ],
)
def test_headless_owner_exports_pass2_preference(config, expected, monkeypatch, tmp_path):
    from _headless_env import headless_owner
    import run_env

    with headless_owner(tmp_path, monkeypatch, config) as owner:
        assert os.environ["GLOSSARY_DEDUPE_TRANSLATIONS"] == expected
        source = str(tmp_path / "Book.epub")
        run_env.build_translation_env(owner, source, "sk-test")
        assert os.environ["GLOSSARY_DEDUPE_TRANSLATIONS"] == expected
        run_env.build_glossary_env(owner, source, "sk-test")
        assert os.environ["GLOSSARY_DEDUPE_TRANSLATIONS"] == expected


def _set_dedup_environment(monkeypatch, enabled):
    monkeypatch.setenv("GLOSSARY_USE_ADVANCED_DETECTION", "0")
    monkeypatch.setenv("GLOSSARY_FUZZY_THRESHOLD", "0.90")
    monkeypatch.setenv("GLOSSARY_DEDUPE_TRANSLATIONS", "1" if enabled else "0")


def test_pass2_off_skips_only_translated_name_deduplication(capsys, monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _set_dedup_environment(monkeypatch, False)
    entries = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Common Translation"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Common Translation"},
    ]

    result = skip_duplicate_entries(entries)

    assert len(result) == 2
    output = capsys.readouterr().out
    assert "PASS 1 complete" in output
    assert "PASS 2 skipped (translation deduplication disabled)" in output


def test_pass1_raw_name_deduplication_stays_active_when_pass2_is_off(capsys, monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _set_dedup_environment(monkeypatch, False)
    entries = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Alpha EN"},
        {"type": "term", "raw_name": "Alpha", "translated_name": "Alpha Alt"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Beta EN"},
    ]

    result = skip_duplicate_entries(entries)

    assert len(result) == 2
    output = capsys.readouterr().out
    assert "PASS 1 complete: 1 duplicates removed" in output
    assert "PASS 2 skipped (translation deduplication disabled)" in output


def test_pass2_on_removes_duplicate_translated_names(capsys, monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _set_dedup_environment(monkeypatch, True)
    entries = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Common Translation"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Common Translation"},
    ]

    result = skip_duplicate_entries(entries)

    assert len(result) == 1
    assert "PASS 2: Translated name deduplication" in capsys.readouterr().out
