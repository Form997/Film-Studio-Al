import json
import pytest
from studio import owner_settings

def test_default_settings_are_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    assert owner_settings.get_owner_settings() == {"font_family": ""}

def test_owner_font_persists_across_reads(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    saved = owner_settings.save_owner_settings("Hai Dat Studio")
    assert saved == {"font_family": "Hai Dat Studio"}
    assert owner_settings.get_owner_settings() == saved
    payload = json.loads((tmp_path / "owner-settings.json").read_text(encoding="utf-8"))
    assert payload["font_family"] == "Hai Dat Studio"

@pytest.mark.parametrize("name", ["", "../secret", "Font; color:red", "x" * 81, "Roboto\nbody{}"])
def test_rejects_unsafe_or_invalid_font_names(name):
    with pytest.raises(ValueError): owner_settings.validate_font_family(name)

def test_trims_font_name():
    assert owner_settings.validate_font_family("  Hai Dat  ") == "Hai Dat"
