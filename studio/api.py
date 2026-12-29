"""Ứng dụng chỉ dành cho localhost; cần xác thực đầy đủ trước khi triển khai SaaS."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
import uuid

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import storage, director, render, film_brain, contracts, engine_contract, continuity, story_engine, experiment, runner, media_audit, pipeline, assembly, owner_settings, asset_registry, production_workflow, prompts

app = FastAPI(title="HAI ĐẤT AI FILM STUDIO", version="2.0.0-alpha")
WEB = Path(__file__).resolve().parent.parent / "web"


def guard(token: str | None):
    expected = os.getenv("STUDIO_TOKEN", "")
    if expected and token != expected:
        raise HTTPException(status_code=401, detail="Sai mã truy cập thao tác ghi")


def get(project_id: str):
    try:
        return storage.load(project_id)
    except (FileNotFoundError, ValueError, AttributeError):
        raise HTTPException(status_code=404, detail="Không tìm thấy dự án")


class OwnerSettingsInput(BaseModel):
    font_family: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,79}$")


class ProjectInput(BaseModel):
    title: str = Field(min_length=1, max_length=140)
    script: str = Field(default="", max_length=100000)


class ScriptInput(BaseModel):
    script: str = Field(max_length=100000)


class CharacterInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    appearance: str = Field(default="", max_length=5000)
    voice: str = Field(default="", max_length=1000)
    costume: str = Field(default="", max_length=2000)
    reference: str = Field(default="", max_length=500)


class SceneInput(BaseModel):
    description: str = Field(min_length=1, max_length=10000)
    dialogue: str = Field(default="", max_length=5000)
    duration: float = Field(default=5, ge=1, le=30)
    camera: str = Field(default="Trung cảnh", max_length=200)
    character_ids: list[str] = Field(default_factory=list)
    asset_ids: list[str] = Field(default_factory=list, max_length=100)


class ReorderInput(BaseModel):
    ids: list[str]


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "2.0.0-alpha", "video_ai": "optional external engine"}


@app.get("/api/owner-settings")
def read_owner_settings():
    try:
        return owner_settings.get_owner_settings()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.put("/api/owner-settings")
def write_owner_settings(body: OwnerSettingsInput, x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Chủ sở hữu cần cấu hình STUDIO_TOKEN trước khi đổi thiết lập.")
    guard(x_studio_token)
    try:
        return owner_settings.save_owner_settings(body.font_family)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/projects")
def list_projects():
    return storage.all_projects()


@app.post("/api/projects")
def create_project(body: ProjectInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = {"id": str(uuid.uuid4()), "title": body.title, "script": body.script, "scenes": [], "characters": []}
    return storage.save(document)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str):
    return get(project_id)


@app.put("/api/projects/{project_id}")
def update_project(project_id: str, body: ProjectInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    document.update({"title": body.title, "script": body.script})
    return storage.save(document)


@app.post("/api/projects/{project_id}/scenes/from-script")
def split_project(project_id: str, body: ScriptInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    document["script"] = body.script
    document["scenes"] = director.split_script(body.script)
    return storage.save(document)


@app.post("/api/projects/{project_id}/characters")
def add_character(project_id: str, body: CharacterInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    character = {"id": str(uuid.uuid4()), **body.model_dump()}
    document["characters"].append(character)
    storage.save(document)
    return character


@app.post("/api/projects/{project_id}/scenes")
def add_scene(project_id: str, body: SceneInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    check_cast(document, body.character_ids)
    scene = {"id": str(uuid.uuid4()), "title": f"Cảnh {len(document['scenes']) + 1}",
             "order": len(document["scenes"]) + 1, "media": None, **body.model_dump()}
    if len(set(scene["asset_ids"])) != len(scene["asset_ids"]):
        raise HTTPException(status_code=422, detail="asset_ids không được trùng")
    registered = {item["asset_id"] for item in asset_registry.list_assets()["assets"]}
    missing = [asset_id for asset_id in scene["asset_ids"] if asset_id not in registered]
    if missing:
        raise HTTPException(status_code=422, detail={"unregistered_asset_ids": missing})
    document["scenes"].append(scene)
    storage.save(document)
    return scene



class SceneUpdate(BaseModel):
    model_config = {"extra": "forbid"}
    description: str = Field(min_length=1, max_length=10000, default="")
    dialogue: str = Field(default="", max_length=5000)
    duration: float = Field(default=5, ge=1, le=30)
    camera: str = Field(default="Trung cảnh", max_length=200)
    character_ids: list[str] = Field(default_factory=list)


def check_cast(document, ids):
    valid = {c["id"] for c in document["characters"]}
    if len(set(ids)) != len(ids) or not set(ids) <= valid:
        raise HTTPException(status_code=422, detail="Nhân vật trùng hoặc không thuộc dự án")


def find_scene(document, scene_id):
    scene = pipeline.scene_in_project(document, scene_id)
    if scene is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy cảnh trong dự án")
    return scene


@app.patch("/api/projects/{project_id}/scenes/{scene_id}")
def edit_scene(project_id: str, scene_id: str, body: SceneUpdate,
               x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    scene = find_scene(document, scene_id)
    check_cast(document, body.character_ids)
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Chưa nhập thay đổi")
    if any(scene.get(k) != v for k, v in changes.items()):
        scene.update(changes)
        scene.pop("verified_media", None)
        storage.save(document)
    return scene


@app.get("/api/projects/{project_id}/scenes/{scene_id}/prompt")
def scene_prompt(project_id: str, scene_id: str):
    document = get(project_id)
    scene = find_scene(document, scene_id)
    return {"positive": prompts.compose_prompt(scene, document["characters"])}


@app.get("/api/projects/{project_id}/subtitles.srt")
def subtitles(project_id: str):
    from fastapi.responses import Response
    data = render.srt_for_scenes(get(project_id)["scenes"])
    return Response(data.encode("utf-8-sig"), media_type="application/x-subrip",
                    headers={"Content-Disposition": 'attachment; filename="scenes.srt"'})


class SceneAssetsInput(BaseModel):
    asset_ids: list[str] = Field(min_length=1, max_length=100)


@app.put("/api/projects/{project_id}/scenes/{scene_id}/assets")
def attach_scene_assets(project_id: str, scene_id: str, body: SceneAssetsInput,
                        x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN")
    guard(x_studio_token)
    if len(set(body.asset_ids)) != len(body.asset_ids):
        raise HTTPException(status_code=422, detail="asset_ids không được trùng")
    document = get(project_id)
    scene = find_scene(document, scene_id)
    registered = {item["asset_id"] for item in asset_registry.list_assets()["assets"]}
    missing = [asset_id for asset_id in body.asset_ids if asset_id not in registered]
    if missing:
        raise HTTPException(status_code=422, detail={"unregistered_asset_ids": missing})
    scene["asset_ids"] = body.asset_ids
    storage.save(document)
    return {"project_id": project_id, "scene_id": scene_id, "asset_ids": body.asset_ids,
            "note": "Đã liên kết; trạng thái xét duyệt và phạm vi quyền sẽ được kiểm tra lúc xuất MP4."}


@app.post("/api/projects/{project_id}/scenes/reorder")
def reorder(project_id: str, body: ReorderInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    old = {scene["id"]: scene for scene in document["scenes"]}
    if len(body.ids) != len(old) or set(body.ids) != set(old):
        raise HTTPException(status_code=422, detail="Danh sách ID cảnh phải khớp hoàn toàn")
    document["scenes"] = [{**old[sid], "order": i + 1} for i, sid in enumerate(body.ids)]
    return storage.save(document)


@app.get("/api/projects/{project_id}/quality")
def quality(project_id: str):
    return director.audit(get(project_id))


@app.get("/api/projects/{project_id}/shotlist")
def shots(project_id: str, aspect: str = "landscape"):
    try:
        return director.shotlist(get(project_id), aspect)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/projects/{project_id}/director")
def film_director(project_id: str, language: str = "vi", aspect: str = "landscape"):
    try:
        return film_brain.direct(get(project_id), language, aspect)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/projects/{project_id}/contract")
def contract_check(project_id: str):
    return contracts.validate_project(get(project_id))


@app.get("/api/projects/{project_id}/generation-plan")
def generation_plan(project_id: str, language: str = "vi", aspect: str = "landscape"):
    try:
        spec = contracts.RenderSpec(language=language, aspect=aspect)
        project = get(project_id)
        validation = contracts.validate_project(project)
        if not validation["valid"]:
            raise HTTPException(status_code=422, detail=validation["issues"])
        plan = film_brain.direct(project, language, aspect)
        requests = [
            engine_contract.GenerationRequest(
                scene_id=str(shot["scene_id"]),
                prompt=shot["prompt"],
                spec=spec,
            ).manifest()
            for shot in plan["shots"]
        ]
        return {"schema_version": contracts.SCHEMA_VERSION,
                "project_id": project_id, "validation": validation,
                "requests": requests, "engine": "not-configured"}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class MotionInput(BaseModel):
    frames: list[dict[str, list[float]]] = Field(min_length=2, max_length=10000)
    jump_threshold: float = Field(default=0.2, gt=0, le=2)


@app.post("/api/analysis/motion")
def analyze_motion(body: MotionInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    try:
        return continuity.motion_report(body.frames, jump_threshold=body.jump_threshold)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/projects/{project_id}/story-plan")
def story_plan(project_id: str, language: str = "vi"):
    try:
        return story_engine.analyze_story(get(project_id), language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class ExperimentEvaluationInput(BaseModel):
    observations: list[dict] = Field(min_length=1, max_length=1000)


@app.get("/api/projects/{project_id}/experiment-plan")
def get_experiment_plan(project_id: str, language: str = "vi", aspect: str = "landscape"):
    try:
        return experiment.experiment_plan(get(project_id), language=language, aspect=aspect)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/experiments/evaluate")
def evaluate_experiment(body: ExperimentEvaluationInput, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    try:
        return experiment.evaluate_observations(body.observations)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class LocalRunInput(BaseModel):
    project_id: str = Field(min_length=1, max_length=100)
    scene_id: str = Field(min_length=1, max_length=100)
    workflow: dict
    model_label: str = Field(default="unverified", max_length=200)


@app.post("/api/experiments/submit-local")
async def submit_local_run(body: LocalRunInput, x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN before local execution")
    guard(x_studio_token)
    try:
        return await runner.submit_local(body.workflow, project_id=body.project_id,
                                         scene_id=body.scene_id, model_label=body.model_label)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=502, detail="Local ComfyUI submission failed")


@app.get("/api/experiments/local-status/{prompt_id}")
async def local_run_status(prompt_id: str, x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN before checking local execution")
    guard(x_studio_token)
    try:
        return await runner.check_local(prompt_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=502, detail="Local ComfyUI history request failed")


class AuditLocalInput(BaseModel):
    filename: str = Field(min_length=5, max_length=255)


@app.post("/api/experiments/audit-local")
def audit_local_output(body: AuditLocalInput, x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN before media audit")
    guard(x_studio_token)
    output_dir = Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "outputs"
    try:
        return media_audit.audit_mp4(str(output_dir), body.filename)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class WorkflowSubmitInput(BaseModel):
    workflow: dict
    model_label: str = Field(default="unverified", max_length=200)


class VerifiedMediaInput(BaseModel):
    filename: str = Field(min_length=5, max_length=255)


@app.get("/api/projects/{project_id}/production-workflow")
def production_workflow_preview(project_id: str):
    """Preview the production stages and review gates without executing them."""
    try:
        return production_workflow.build_production_plan(get(project_id))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/projects/{project_id}/pipeline-preview")
def pipeline_preview(project_id: str, language: str = "vi"):
    try:
        return pipeline.preview(project_id, language=language)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.post("/api/projects/{project_id}/scenes/{scene_id}/submit-workflow")
async def pipeline_submit(project_id: str, scene_id: str, body: WorkflowSubmitInput,
                          x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN")
    guard(x_studio_token)
    try:
        return await pipeline.submit(project_id, scene_id, body.workflow, model_label=body.model_label)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=502, detail="Local video workflow submission failed")


@app.post("/api/projects/{project_id}/scenes/{scene_id}/attach-verified")
def pipeline_attach(project_id: str, scene_id: str, body: VerifiedMediaInput,
                    x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN")
    guard(x_studio_token)
    try:
        return pipeline.verify_and_attach(project_id, scene_id, body.filename)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


class AssemblyInput(BaseModel):
    width: int = 1280
    height: int = 720
    fps: int = 24


@app.post("/api/projects/{project_id}/assemble")
def assemble_project(project_id: str, body: AssemblyInput,
                     x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN")
    guard(x_studio_token)
    try:
        return assembly.assemble(project_id, width=body.width, height=body.height, fps=body.fps)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except (RuntimeError, OSError, subprocess.SubprocessError):
        raise HTTPException(status_code=502, detail="Local FFmpeg assembly failed")


@app.get("/api/projects/{project_id}/assembled.mp4")
def download_assembled(project_id: str, x_studio_token: str | None = Header(None)):
    if not os.getenv("STUDIO_TOKEN"):
        raise HTTPException(status_code=403, detail="Configure STUDIO_TOKEN")
    guard(x_studio_token)
    try:
        uuid.UUID(project_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid project ID")
    document = get(project_id)
    try:
        asset_registry.authorize_project_export(document, scope='production')
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    name = contracts.export_filename(document, "assembled")
    path = Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "renders" / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No assembled video")
    return FileResponse(path, filename=name, media_type="video/mp4", headers={"Cache-Control": "no-store"})


@app.post("/api/projects/{project_id}/render")
def render_project(project_id: str, x_studio_token: str | None = Header(None)):
    guard(x_studio_token)
    document = get(project_id)
    try:
        asset_registry.authorize_project_export(document, scope='production')
        result = render.render(document)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(status_code=502, detail="Local FFmpeg preview failed")
    return {"download_url": f"/api/projects/{project_id}/render.mp4", "file": result.name}


@app.get("/api/projects/{project_id}/render.mp4")
def download(project_id: str):
    document = get(project_id)
    try:
        asset_registry.authorize_project_export(document, scope='production')
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    path = Path(os.getenv("STUDIO_HOME", "./data")).resolve() / "renders" / contracts.export_filename(document, "preview")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Chưa xuất bản MP4")
    return FileResponse(path, filename="hai-dat-film-" + path.name, media_type="video/mp4",
                        headers={"Cache-Control": "no-store"})


app.include_router(asset_registry.router)

app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")
