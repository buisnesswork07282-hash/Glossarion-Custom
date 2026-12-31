from __future__ import annotations

from pathlib import Path
import sys

import pytest

SRC = Path(__file__).resolve().parents[2]
MOBILE_APP = SRC / "mobile" / "app"
for path in (str(SRC), str(MOBILE_APP)):
    if path not in sys.path:
        sys.path.insert(0, path)


def _env(monkeypatch, pass2: bool) -> None:
    monkeypatch.setenv("GLOSSARY_DEDUPE_TRANSLATIONS", "1" if pass2 else "0")
    monkeypatch.setenv("GLOSSARY_SKIP_IDENTICAL_ENTRIES", "0")
    monkeypatch.setenv("GLOSSARY_CJK_SCRIPT_FILTER", "0")
    monkeypatch.setenv("GLOSSARY_SKIP_GENDER_TRACKING", "1")
    monkeypatch.setenv("GLOSSARY_ALIAS_AWARE_NAME_MATCHING", "0")
    # Pass 1 must ignore the configured fuzzy mode and threshold.
    monkeypatch.setenv("GLOSSARY_DUPLICATE_ALGORITHM", "auto")
    monkeypatch.setenv("GLOSSARY_USE_ADVANCED_DETECTION", "1")
    monkeypatch.setenv("GLOSSARY_FUZZY_THRESHOLD", "0.10")


def test_pass1_keeps_different_chinese_raw_names_and_only_drops_exact_duplicates(monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _env(monkeypatch, pass2=False)
    first = {
        "type": "term",
        "raw_name": "天火液",
        "translated_name": "Heavenfire Liquid",
        "description": "first description",
        "custom_field": "first value",
    }
    duplicate = {
        "type": "term",
        "raw_name": "天火液",
        "translated_name": "Alternate Liquid",
        "description": "second description",
        "other_field": "must not be merged",
    }
    true_person = {
        "type": "character",
        "raw_name": "天火真人",
        "translated_name": "Heavenfire True Person",
    }
    upper_venerable = {
        "type": "character",
        "raw_name": "天火上人",
        "translated_name": "Heavenfire Venerable",
    }
    trailing_space = {
        "type": "term",
        "raw_name": "天火液 ",
        "translated_name": "Heavenfire Liquid (spaced)",
    }

    result = skip_duplicate_entries([first, duplicate, true_person, upper_venerable, trailing_space])

    assert result == [first, true_person, upper_venerable, trailing_space]
    assert result[0] is first
    assert result[0]["description"] == "first description"
    assert "other_field" not in result[0]
    assert "custom_field" in result[0]


def test_pass1_is_case_sensitive_and_does_not_use_fuzzy_similarity(monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _env(monkeypatch, pass2=False)
    rows = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Alpha EN"},
        {"type": "term", "raw_name": "alpha", "translated_name": "alpha EN"},
        {"type": "term", "raw_name": "AlphaX", "translated_name": "Alpha X EN"},
    ]

    result = skip_duplicate_entries(rows)

    assert result == rows


def test_pass2_off_skips_translated_name_deduplication(monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _env(monkeypatch, pass2=False)
    rows = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Common Translation"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Common Translation"},
    ]

    assert skip_duplicate_entries(rows) == rows


def test_pass2_on_still_removes_identical_translated_names(monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries

    _env(monkeypatch, pass2=True)
    rows = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Common Translation"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Common Translation"},
    ]

    assert len(skip_duplicate_entries(rows)) == 1


def test_pass2_setting_defaults_to_on_and_is_visible_in_glossary_settings():
    from glossarion_mobile.ui.settings.model import tile_kind
    from glossarion_mobile.ui.settings.schema_access import SchemaAccess

    schema = SchemaAccess()
    key = "glossary_dedupe_translations"
    spec = schema.spec(key)

    assert spec is not None
    assert str(getattr(spec, "type", "")).lower() == "bool"
    assert tile_kind(spec) == "switch"
    assert schema.effective_default(key) is True
    section = schema.section_for_key(key)
    assert section is not None
    assert section.id == "translation_defaults"


def test_pass2_mobile_setting_coerces_and_controls_extraction(monkeypatch):
    from extract_glossary_from_epub import skip_duplicate_entries
    from headless_owner import HeadlessOwner
    from glossarion_mobile.ui.settings.schema_access import SchemaAccess

    key = "glossary_dedupe_translations"
    schema = SchemaAccess()

    # This mobile-only virtual setting is absent from the desktop schema, but its
    # switch must still accept both Boolean values before MobileConfigStore saves it.
    assert schema.coerce(key, False) is False
    assert schema.coerce(key, True) is True

    rows = [
        {"type": "term", "raw_name": "Alpha", "translated_name": "Common Translation"},
        {"type": "term", "raw_name": "Beta", "translated_name": "Common Translation"},
    ]
    _env(monkeypatch, pass2=True)

    # HeadlessOwner applies the saved mobile setting to the extraction environment.
    owner = object.__new__(HeadlessOwner)
    owner.config = {key: False}
    owner._initialize_mobile_only_environment_variables()
    assert skip_duplicate_entries(rows) == rows

    owner.config[key] = True
    owner._initialize_mobile_only_environment_variables()
    assert len(skip_duplicate_entries(rows)) == 1


def test_gender_tracker_keeps_different_raw_name_strings_separate():
    from gender_tracking import collapse_tracked_gender_variants

    tracker = {
        "entries": {
            "alpha": {
                "decision": "auto",
                "occurrences": [
                    {"gender": "male", "chapter_num": 1, "chapter_file": "one.xhtml"},
                    {"gender": "female", "chapter_num": 2, "chapter_file": "two.xhtml"},
                ],
            }
        }
    }
    rows = [
        {"type": "character", "raw_name": "Alpha", "translated_name": "Alpha", "gender": "Male"},
        {"type": "character", "raw_name": "alpha", "translated_name": "Alpha", "gender": "Female"},
    ]

    result, _collapsed = collapse_tracked_gender_variants(
        rows, tracker, has_gender=lambda _entry: True
    )

    assert [entry["raw_name"] for entry in result] == ["Alpha", "alpha"]


def test_gender_tracker_does_not_merge_fields_for_exact_duplicate_raw_names():
    from gender_tracking import collapse_tracked_gender_variants

    tracker = {
        "entries": {
            "alpha": {
                "decision": "auto",
                "occurrences": [
                    {"gender": "male", "chapter_num": 1, "chapter_file": "one.xhtml"},
                    {"gender": "female", "chapter_num": 2, "chapter_file": "two.xhtml"},
                ],
            }
        }
    }
    first = {
        "type": "character",
        "raw_name": "Alpha",
        "translated_name": "First translation",
        "gender": "Male",
        "description": "keep this",
    }
    second = {
        "type": "character",
        "raw_name": "Alpha",
        "translated_name": "Second translation",
        "gender": "Female",
        "extra": "do not merge",
    }

    result, collapsed = collapse_tracked_gender_variants(
        [first, second], tracker, has_gender=lambda _entry: True
    )

    assert collapsed == 1
    assert result == [first]
    assert "extra" not in result[0]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

