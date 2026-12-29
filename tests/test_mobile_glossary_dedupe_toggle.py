from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
MOBILE_APP = ROOT / "src" / "mobile" / "app"
for path in (str(SRC), str(MOBILE_APP)):
    if path not in sys.path:
        sys.path.insert(0, path)


def test_mobile_settings_exposes_pass2_toggle_with_on_default():
    from glossarion_mobile.ui.settings.model import tile_kind
    from glossarion_mobile.ui.settings.schema_access import SchemaAccess

    key = "glossary_dedupe_translations"
    schema = SchemaAccess()
    spec = schema.spec(key)

    assert spec is not None
    assert spec_type(spec) == "bool"
    assert tile_kind(spec) == "switch"
    assert schema.effective_default(key) is True
    assert schema.coerce(key, False) is False
    assert schema.coerce(key, "false") is False
    section = schema.section_for_key(key)
    assert section is not None
    assert section.id == "translation_defaults"
    assert key in section.keys


def spec_type(spec):
    return str(getattr(spec, "type", "")).lower()


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({}, "1"),
        ({"glossary_dedupe_translations": True}, "1"),
        ({"glossary_dedupe_translations": False}, "0"),
        ({"glossary_dedupe_translations": "false"}, "0"),
    ],
)
def test_headless_owner_exports_saved_pass2_preference(config, expected, monkeypatch):
    from headless_owner import HeadlessOwner

    monkeypatch.delenv("GLOSSARY_DEDUPE_TRANSLATIONS", raising=False)
    HeadlessOwner(config)
    assert os.environ["GLOSSARY_DEDUPE_TRANSLATIONS"] == expected
