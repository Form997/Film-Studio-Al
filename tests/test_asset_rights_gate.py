import uuid
import pytest
from studio import asset_registry


def setup_registry(tmp_path, monkeypatch, *, status="approved", scopes=None):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    asset_id = str(uuid.uuid4())
    asset_registry._write({
        "schema_version": "1.0",
        "assets": [{
            "asset_id": asset_id, "display_name": "Scene resource",
            "asset_type": "video", "creator": "Creator", "rights_holder": "Holder",
            "source_uri": "local:media", "license_id": "license-x",
            "allowed_scopes": scopes if scopes is not None else ["production"],
            "review_status": status,
        }],
        "audit_log": [],
    })
    return asset_id


def project_with_asset(asset_id):
    return {"id": str(uuid.uuid4()), "scenes": [
        {"id": "scene-1", "asset_ids": [asset_id]},
    ]}


def test_export_authorized_when_asset_approved_and_scope_allowed(tmp_path, monkeypatch):
    asset_id = setup_registry(tmp_path, monkeypatch)
    result = asset_registry.authorize_project_export(project_with_asset(asset_id))
    assert result["authorized"] is True
    assert result["scope"] == "production"
    assert asset_registry.read_audit_log()["audit_log"][-1]["event"] == "export_authorized"


@pytest.mark.parametrize("status", ["unverified", "pending", "rejected", "revoked"])
def test_export_denied_for_nonapproved_asset(tmp_path, monkeypatch, status):
    asset_id = setup_registry(tmp_path, monkeypatch, status=status)
    with pytest.raises(ValueError, match="Asset Rights Gate blocked"):
        asset_registry.authorize_project_export(project_with_asset(asset_id))
    assert asset_registry.read_audit_log()["audit_log"][-1]["event"] == "export_blocked"


def test_export_denied_when_production_scope_missing(tmp_path, monkeypatch):
    asset_id = setup_registry(tmp_path, monkeypatch, scopes=["commercial"])
    with pytest.raises(ValueError, match="scope_not_allowed"):
        asset_registry.authorize_project_export(project_with_asset(asset_id))


def test_export_denied_when_scene_has_no_asset_links(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    project = {"id": str(uuid.uuid4()), "scenes": [{"id": "scene-1", "asset_ids": []}]}
    with pytest.raises(ValueError, match="scene_has_no_registered_assets"):
        asset_registry.authorize_project_export(project)


def test_export_denied_for_unknown_asset_id(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    project = project_with_asset(str(uuid.uuid4()))
    with pytest.raises(ValueError, match="asset_not_registered"):
        asset_registry.authorize_project_export(project)


def test_export_denied_for_empty_project(tmp_path, monkeypatch):
    setup_registry(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="project_has_no_scenes"):
        asset_registry.authorize_project_export({"id": str(uuid.uuid4()), "scenes": []})
