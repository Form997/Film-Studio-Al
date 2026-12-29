import io
import json
import subprocess
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient
import pytest
from studio import api as server
from studio import comfy
from studio.director import split_script
from studio.render import srt_for_scenes


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.delenv("STUDIO_TOKEN", raising=False)
    monkeypatch.delenv("COMFYUI_ALLOW_REMOTE", raising=False)
    return TestClient(server.app)


def make_project(client):
    r = client.post("/api/projects", json={"title": "Phim miền Tây"})
    assert r.status_code == 200, r.text
    p = r.json()
    s = client.post(f"/api/projects/{p['id']}/scenes", json={
        "description": "Cảnh mở đầu", "dialogue": "Xin chào miền Tây!", "duration": 1
    })
    assert s.status_code == 200, s.text
    return p, s.json()


def test_script_segments_and_unicode():
    parts = split_script("Cảnh 1: Bình minh\nGhe nhỏ\n\nCảnh 2: Chợ nổi\nNắng lên")
    assert len(parts) == 2
    subtitles = srt_for_scenes([{"duration": 1.5, "dialogue": "Đất Mũi Cà Mau"},
                               {"duration": 2, "dialogue": "Tiếng đờn kìm"}])
    assert "00:00:01,500 --> 00:00:03,500" in subtitles
    assert "Đất Mũi Cà Mau" in subtitles


def test_end_to_end_crud(client):
    p, s = make_project(client)
    char = client.post(f"/api/projects/{p['id']}/characters", json={"name": "Ông Bảy", "appearance": "khăn rằn"})
    assert char.status_code == 200
    update = client.patch(f"/api/projects/{p['id']}/scenes/{s['id']}",
                          json={"character_ids": [char.json()["id"]], "description": "Cà Mau"})
    assert update.status_code == 200
    assert update.json()["dialogue"] == "Xin chào miền Tây!"
    assert client.get(f"/api/projects/{p['id']}/production-workflow").json()["stage_count"] == 10
    prompt = client.get(f"/api/projects/{p['id']}/scenes/{s['id']}/prompt").json()
    assert "Ông Bảy" in prompt["positive"] and "khăn rằn" in prompt["positive"]
    bad = client.patch(f"/api/projects/{p['id']}/scenes/{s['id']}", json={"character_ids": ["fake"]})
    assert bad.status_code == 422
    assert client.patch(f"/api/projects/{p['id']}/scenes/{s['id']}",
                        json={"asset_ids": ["unknown"]}).status_code == 422
    assert client.get(f"/api/projects/{p['id']}").json()["scenes"][0] == update.json()
    assert len(client.get("/api/projects").json()) == 1


def register_image(client, monkeypatch, p, scene):
    monkeypatch.setenv("STUDIO_TOKEN", "owner-test")
    headers = {"X-Studio-Token": "owner-test"}
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "teal").save(buffer, format="PNG")
    import hashlib
    meta = {"asset_type": "image", "display_name": "Ảnh thử", "creator": "Test",
            "rights_holder": "Test", "license_id": "test-only", "allowed_scopes": ["production"],
            "source_uri": "sha256:" + hashlib.sha256(buffer.getvalue()).hexdigest()}
    assert client.post("/api/assets", json=meta).status_code == 401
    result = client.post("/api/assets", headers=headers, json=meta)
    assert result.status_code == 201
    asset = result.json()
    assert asset["review_status"] == "unverified"
    route = f"/api/projects/{p['id']}/scenes/{scene['id']}/assets"
    assert client.put(route, headers=headers, json={"asset_ids": [asset["asset_id"]]}).status_code == 200
    return headers, "/api/assets/" + asset["asset_id"] + "/review"


def test_image_metadata_requires_review(client, monkeypatch):
    p, scene = make_project(client)
    headers, _ = register_image(client, monkeypatch, p, scene)
    blocked = client.post(f"/api/projects/{p['id']}/render", headers=headers)
    assert blocked.status_code == 422 and "asset_not_approved" in blocked.text
    assert client.get(f"/media/{p['id']}/assets/secrets.txt").status_code == 404


def test_workflow_substitution(tmp_path):
    (tmp_path / "test.json").write_text(json.dumps({"1": {"class_type": "TestNode", "inputs": {
        "text": "Xin chào {{PROMPT}}", "seed": "{{SEED}}", "number": "{{WIDTH}}"}}}))
    result = comfy.load_workflow(tmp_path, "test.json", {"{{PROMPT}}": "Cà Mau", "{{SEED}}": 17, "{{WIDTH}}": 1280})
    assert result["1"]["inputs"]["seed"] == 17
    assert result["1"]["inputs"]["text"] == "Xin chào Cà Mau"
    with pytest.raises(comfy.ComfyError):
        comfy.load_workflow(tmp_path, "../../passwd", {})


def test_render_with_titlecard(client, monkeypatch):
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg unavailable")
    p, scene = make_project(client)
    headers, review = register_image(client, monkeypatch, p, scene)
    assert client.put(review, headers=headers, json={"review_status": "approved"}).status_code == 200
    project = f"/api/projects/{p['id']}"
    result = client.post(project + "/render", headers=headers)
    assert result.status_code == 200, result.text
    url = result.json()["download_url"]
    assert client.get(url).content[4:8] == b"ftyp"
    assert "Xin chào miền Tây" in client.get(project + "/subtitles.srt").content.decode("utf-8-sig")
    # The new scene still has approved sources, but the previous MP4 belongs
    # to an earlier edit. It must not be returned by the current URL.
    edited = client.patch(project + "/scenes/" + scene["id"], headers=headers,
                          json={"description": "Đổi lời giới thiệu"})
    assert edited.status_code == 200
    assert client.get(url).status_code == 404
    assert client.post(project + "/render", headers=headers).status_code == 200
    assert client.get(url).status_code == 200
    assert client.put(review, headers=headers, json={"review_status": "revoked"}).status_code == 200
    assert client.get(url).status_code == 403


def test_token_on_writes(client, monkeypatch):
    monkeypatch.setenv("STUDIO_TOKEN", "secret-key")
    assert client.post("/api/projects", json={"title": "Bí mật"}).status_code == 401
    r = client.post("/api/projects", json={"title": "Hợp lệ"}, headers={"X-Studio-Token": "secret-key"})
    assert r.status_code == 200
