from pathlib import Path
from fastapi.testclient import TestClient
from studio.api import app


def test_scene_asset_linkage_and_render_rights_gate(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "test-owner-token")
    client = TestClient(app)
    headers = {"X-Studio-Token": "test-owner-token"}

    project_response = client.post("/api/projects", json={"title": "Rights test", "script": ""}, headers=headers)
    assert project_response.status_code == 200
    project_id = project_response.json()["id"]

    asset_response = client.post("/api/assets", headers=headers, json={
        "asset_type": "video", "display_name": "Scene clip",
        "creator": "Creator", "rights_holder": "Holder",
        "source_uri": "local:clip.mp4", "license_id": "license-test",
        "allowed_scopes": ["production"],
    })
    assert asset_response.status_code == 201
    asset_id = asset_response.json()["asset_id"]

    scene_response = client.post(f"/api/projects/{project_id}/scenes", headers=headers, json={
        "description": "Scene one", "asset_ids": [asset_id],
    })
    assert scene_response.status_code == 200
    scene_id = scene_response.json()["id"]
    assert scene_response.json()["asset_ids"] == [asset_id]

    blocked = client.post(f"/api/projects/{project_id}/render", headers=headers)
    assert blocked.status_code == 422
    assert "Asset Rights Gate blocked" in blocked.json()["detail"]

    review_response = client.put(f"/api/assets/{asset_id}/review", headers=headers, json={
        "review_status": "approved", "review_note": "Owner reviewed source proof",
    })
    assert review_response.status_code == 200

    monkeypatch.setattr("studio.api.render.render", lambda project: Path("generated.mp4"))
    allowed = client.post(f"/api/projects/{project_id}/render", headers=headers)
    assert allowed.status_code == 200
    assert allowed.json()["file"] == "generated.mp4"


def test_scene_creation_rejects_unregistered_asset_id(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "test-owner-token")
    client = TestClient(app)
    headers = {"X-Studio-Token": "test-owner-token"}
    project_id = client.post("/api/projects", headers=headers, json={"title": "Test", "script": ""}).json()["id"]
    response = client.post(f"/api/projects/{project_id}/scenes", headers=headers, json={
        "description": "Scene", "asset_ids": ["not-in-registry"],
    })
    assert response.status_code == 422
