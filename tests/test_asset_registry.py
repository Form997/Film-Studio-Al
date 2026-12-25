import json
import pytest
from fastapi import HTTPException
from studio import asset_registry


def test_registry_starts_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    assert asset_registry.list_assets() == {"schema_version": "1.0", "assets": []}
    assert asset_registry.read_audit_log() == {"audit_log": []}


def test_register_asset_starts_unverified_and_audits(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "owner-secret")
    body = asset_registry.AssetCreate(
        asset_type="audio", display_name="Theme", creator="Hai Dat",
        rights_holder="Hai Dat", source_uri="local:recording-01",
        license_id="owner-created", allowed_scopes=["production"],
    )
    item = asset_registry.register_asset(body, "owner-secret")
    assert item["review_status"] == "unverified"
    saved = json.loads((tmp_path / "assets-registry.json").read_text(encoding="utf-8"))
    assert saved["assets"][0]["asset_id"] == item["asset_id"]
    assert saved["audit_log"][0]["event"] == "asset_registered"


def test_review_status_change_records_history(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "owner-secret")
    body = asset_registry.AssetCreate(
        asset_type="font", display_name="Studio Font", creator="Owner",
        rights_holder="Owner", source_uri="local:font", license_id="license-A",
    )
    item = asset_registry.register_asset(body, "owner-secret")
    reviewed = asset_registry.review_asset(
        item["asset_id"], asset_registry.ReviewInput(review_status="approved", review_note="Proof checked"),
        "owner-secret",
    )
    assert reviewed["review_status"] == "approved"
    assert reviewed["verified_by"] == "studio_owner"
    assert len(asset_registry.read_audit_log()["audit_log"]) == 2


def test_write_requires_configured_token(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    with pytest.raises(HTTPException) as exc:
        asset_registry._guard(None)
    assert exc.value.status_code == 403


def test_write_rejects_wrong_token(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_TOKEN", "expected")
    with pytest.raises(HTTPException) as exc:
        asset_registry._guard("incorrect")
    assert exc.value.status_code == 401


def test_review_unknown_asset_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "owner-secret")
    with pytest.raises(HTTPException) as exc:
        asset_registry.review_asset("not-found", asset_registry.ReviewInput(review_status="approved"), "owner-secret")
    assert exc.value.status_code == 404
