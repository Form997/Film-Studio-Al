"""Exercise export invalidation with isolated local files and no production assets."""
import subprocess
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from studio import api, contracts, render, storage


def sample():
    return {
        "id": str(uuid.uuid4()),
        "scenes": [
            {"id": "s1", "description": "First", "asset_ids": ["original"]},
            {"id": "s2", "description": "Last", "asset_ids": ["next"]},
        ],
    }


@pytest.mark.parametrize("kind,route", [("preview", "render.mp4"), ("assembled", "assembled.mp4")])
def test_current_approval_cannot_serve_a_previous_revision(tmp_path, monkeypatch, kind, route):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setenv("STUDIO_TOKEN", "fixture")
    project = storage.save(sample())
    # Isolate revision matching, assuming the current list passed the independent rights gate.
    monkeypatch.setattr(api.asset_registry, "authorize_project_export", lambda *a, **kw: {})
    client = TestClient(api.app, headers={"X-Studio-Token": "fixture"})
    url = f"/api/projects/{project['id']}/{route}"
    renders = tmp_path / "renders"
    renders.mkdir()
    path = renders / contracts.export_filename(project, kind)
    path.write_bytes(b"original revision")
    response = client.get(url)
    assert response.content == b"original revision"
    assert response.headers["cache-control"] == "no-store"
    project["scenes"][0]["asset_ids"] = ["replacement"]
    storage.save(project)
    assert client.get(url).status_code == 404
    assert path.read_bytes() == b"original revision"


def test_order_and_media_hash_are_part_of_the_revision():
    project = sample()
    first = contracts.export_filename(project, "assembled")
    project["scenes"].reverse()
    second = contracts.export_filename(project, "assembled")
    project["scenes"][0]["verified_media"] = {"filename": "test.mp4", "sha256": "1"*64}
    third = contracts.export_filename(project, "assembled")
    project["scenes"][0]["verified_media"]["sha256"] = "2"*64
    assert len({first, second, third, contracts.export_filename(project, "assembled")}) == 4


@pytest.mark.parametrize("fault", ["timeout", "nonzero", "empty"])
def test_failed_preview_never_replaces_last_good_copy(tmp_path, monkeypatch, fault):
    monkeypatch.setenv("STUDIO_HOME", str(tmp_path))
    monkeypatch.setattr(render.shutil, "which", lambda name: name)
    monkeypatch.setattr(render, "_still", lambda *args: None)
    project = sample()
    target = tmp_path / "renders" / contracts.export_filename(project, "preview")
    target.parent.mkdir()
    target.write_bytes(b"good")

    def fake_ffmpeg(command, **kwargs):
        if "concat" in command:
            Path(command[-1]).write_bytes(b"" if fault == "empty" else b"partial")
            if fault == "timeout":
                raise subprocess.TimeoutExpired(command, 600)
            if fault == "nonzero":
                raise subprocess.CalledProcessError(1, command)
        else:
            Path(command[-1]).write_bytes(b"clip")

    monkeypatch.setattr(render.subprocess, "run", fake_ffmpeg)
    with pytest.raises((RuntimeError, subprocess.SubprocessError)):
        render.render(project)
    assert target.read_bytes() == b"good"
    assert list(target.parent.iterdir()) == [target]
