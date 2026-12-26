"""Local-first registry for resource provenance and owner review.

Technical file checks do not establish copyright ownership or license validity.
"""
from __future__ import annotations

import json
import os
import secrets
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/api/assets", tags=["asset-registry"])
AssetType = Literal["font", "script", "character", "logo", "image", "video", "audio", "ai_model", "dataset", "plugin", "other"]
ReviewStatus = Literal["unverified", "pending", "approved", "rejected", "revoked"]
UsageScope = Literal["production", "commercial", "redistribution", "embedding"]


def registry_path() -> Path:
    return Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "assets-registry.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read() -> dict:
    path = registry_path()
    if not path.exists():
        return {"schema_version": "1.0", "assets": [], "audit_log": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("Không đọc được sổ đăng bộ tư liệu.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("assets"), list) or not isinstance(data.get("audit_log"), list):
        raise RuntimeError("Cấu trúc sổ đăng bộ tư liệu không hợp lệ.")
    return data


def _write(data: dict) -> None:
    path = registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tempname = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tempname, path)
    finally:
        if os.path.exists(tempname):
            os.unlink(tempname)


def _record(data: dict, event: str, asset_id: str | None, actor: str, details: dict) -> None:
    data["audit_log"].append({
        "event_id": str(uuid.uuid4()), "timestamp": _utc_now(),
        "event": event, "asset_id": asset_id, "actor": actor,
        "details": details,
    })


def _guard(token: str | None) -> str:
    expected = os.getenv("STUDIO_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=403, detail="Chủ sở hữu cần cấu hình STUDIO_TOKEN.")
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Sai mã truy cập thao tác ghi.")
    return "studio_owner"


class AssetCreate(BaseModel):
    asset_type: AssetType
    display_name: str = Field(min_length=1, max_length=180)
    creator: str = Field(min_length=1, max_length=180)
    rights_holder: str = Field(min_length=1, max_length=180)
    source_uri: str = Field(min_length=1, max_length=2048)
    license_id: str = Field(min_length=1, max_length=120)
    license_text_uri: str = Field(default="", max_length=2048)
    allowed_scopes: list[UsageScope] = Field(default_factory=list, max_length=4)
    proof_reference: str = Field(default="", max_length=2048)
    notes: str = Field(default="", max_length=4000)

    @field_validator("display_name", "creator", "rights_holder", "source_uri", "license_id")
    @classmethod
    def trim_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Trường bắt buộc không được để trống.")
        return value


class ReviewInput(BaseModel):
    review_status: Literal["pending", "approved", "rejected", "revoked"]
    review_note: str = Field(default="", max_length=4000)
    proof_reference: str | None = Field(default=None, max_length=2048)

def authorize_project_export(project: dict, *, scope: UsageScope = "production") -> dict:
    """Fail closed unless every scene references approved assets for the requested scope."""
    data = _read()
    indexed = {item.get("asset_id"): item for item in data["assets"] if isinstance(item, dict)}
    issues: list[dict] = []
    scenes = project.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        issues.append({"scene_id": None, "asset_id": None, "reason": "project_has_no_scenes"})
    for scene in scenes if isinstance(scenes, list) else []:
        if not isinstance(scene, dict):
            issues.append({"scene_id": None, "asset_id": None, "reason": "invalid_scene_record"})
            continue
        scene_id = scene.get("id")
        asset_ids = scene.get("asset_ids", [])
        if not isinstance(asset_ids, list) or not asset_ids:
            issues.append({"scene_id": scene_id, "asset_id": None, "reason": "scene_has_no_registered_assets"})
            continue
        if any(not isinstance(asset_id, str) or not asset_id.strip() for asset_id in asset_ids):
            issues.append({"scene_id": scene_id, "asset_id": None, "reason": "asset_ids_must_be_nonempty_strings"})
            continue
        if len(set(asset_ids)) != len(asset_ids):
            issues.append({"scene_id": scene_id, "asset_id": None, "reason": "duplicate_asset_ids"})
        for asset_id in asset_ids:
            asset = indexed.get(asset_id)
            if asset is None:
                issues.append({"scene_id": scene_id, "asset_id": asset_id, "reason": "asset_not_registered"})
                continue
            if asset.get("review_status") != "approved":
                issues.append({"scene_id": scene_id, "asset_id": asset_id,
                               "reason": "asset_not_approved", "review_status": asset.get("review_status")})
            if scope not in asset.get("allowed_scopes", []):
                issues.append({"scene_id": scene_id, "asset_id": asset_id,
                               "reason": "scope_not_allowed", "required_scope": scope})
    event = "export_blocked" if issues else "export_authorized"
    _record(data, event, None, "studio_owner", {
        "project_id": str(project.get("id", "")),
        "scope": scope, "scene_count": len(scenes) if isinstance(scenes, list) else 0,
        "issues": issues,
    })
    _write(data)
    if issues:
        raise ValueError("Asset Rights Gate blocked MP4 export: " + json.dumps(issues, ensure_ascii=False))
    return {"authorized": True, "scope": scope, "scene_count": len(scenes), "audit_event": event}


@router.get("")
def list_assets():
    data = _read()
    return {"schema_version": data["schema_version"], "assets": data["assets"]}


@router.get("/audit")
def read_audit_log():
    return {"audit_log": _read()["audit_log"]}


@router.post("", status_code=201)
def register_asset(body: AssetCreate, x_studio_token: str | None = Header(default=None)):
    actor = _guard(x_studio_token)
    data = _read()
    asset_id = str(uuid.uuid4())
    item = {
        "asset_id": asset_id, **body.model_dump(),
        "review_status": "unverified",
        "verified_by": None, "verified_at": None,
        "created_at": _utc_now(), "updated_at": _utc_now(),
    }
    data["assets"].append(item)
    _record(data, "asset_registered", asset_id, actor, {"initial_status": "unverified"})
    _write(data)
    return item


@router.put("/{asset_id}/review")
def review_asset(asset_id: str, body: ReviewInput, x_studio_token: str | None = Header(default=None)):
    actor = _guard(x_studio_token)
    data = _read()
    item = next((asset for asset in data["assets"] if asset.get("asset_id") == asset_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tư liệu.")
    previous = item["review_status"]
    item["review_status"] = body.review_status
    if body.proof_reference is not None:
        item["proof_reference"] = body.proof_reference
    item["verified_by"] = actor if body.review_status == "approved" else None
    item["verified_at"] = _utc_now() if body.review_status == "approved" else None
    item["updated_at"] = _utc_now()
    _record(data, "asset_review_changed", asset_id, actor, {
        "from": previous, "to": body.review_status, "review_note": body.review_note,
        "proof_reference_updated": body.proof_reference is not None,
    })
    _write(data)
    return item
