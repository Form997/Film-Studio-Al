"""Explainable anime production workflow preview inspired by seeconever/anime-studio.

This module plans departments and human review gates; it does not execute AI models
or claim that media has been generated.
"""
from __future__ import annotations

from .contracts import canonical_hash


WORKFLOW_VERSION = "0.1.0"

STAGES = (
    {
        "id": "story",
        "name": "Kịch bản và nhịp truyện",
        "department": "story",
        "requires": ("script",),
        "outputs": ("story_plan",),
        "approval_checkpoint": False,
    },
    {
        "id": "cast",
        "name": "Hồ sơ nhân vật và tính liên tục",
        "department": "characters",
        "requires": ("script",),
        "outputs": ("character_bible", "reference_sheets"),
        "approval_checkpoint": True,
    },
    {
        "id": "storyboard",
        "name": "Storyboard và shot list",
        "department": "director",
        "requires": ("script", "scenes"),
        "outputs": ("storyboard", "shotlist"),
        "approval_checkpoint": True,
    },
    {
        "id": "keyframes",
        "name": "Keyframe / hình chủ chốt",
        "department": "image_generation",
        "requires": ("scenes",),
        "outputs": ("keyframes",),
        "approval_checkpoint": True,
    },
    {
        "id": "color",
        "name": "Màu sắc và ánh sáng",
        "department": "color",
        "requires": ("keyframes",),
        "outputs": ("color_frames",),
        "approval_checkpoint": True,
    },
    {
        "id": "motion",
        "name": "Chuyển động và nội suy",
        "department": "animation",
        "requires": ("color_frames",),
        "outputs": ("motion_clips",),
        "approval_checkpoint": False,
    },
    {
        "id": "cleanup",
        "name": "Hiệu ứng, cleanup và kiểm tra liên tục",
        "department": "vfx_qa",
        "requires": ("motion_clips",),
        "outputs": ("clean_clips", "continuity_report"),
        "approval_checkpoint": False,
    },
    {
        "id": "audio",
        "name": "Lời thoại, giọng, nhạc và âm thanh",
        "department": "audio",
        "requires": ("scenes",),
        "outputs": ("audio_tracks",),
        "approval_checkpoint": True,
    },
    {
        "id": "assembly",
        "name": "Dựng timeline và xuất bản nháp",
        "department": "editor",
        "requires": ("clean_clips",),
        "outputs": ("assembled_video",),
        "approval_checkpoint": True,
    },
    {
        "id": "final_qa",
        "name": "QA khung hình, âm thanh và metadata",
        "department": "quality",
        "requires": ("assembled_video",),
        "outputs": ("qa_report",),
        "approval_checkpoint": True,
    },
)


def _available_artifacts(project: dict) -> set[str]:
    artifacts: set[str] = set()
    if str(project.get("script", "")).strip():
        artifacts.add("script")
    scenes = project.get("scenes", [])
    if isinstance(scenes, list) and scenes:
        artifacts.add("scenes")
        if all(isinstance(scene, dict) and scene.get("verified_media") for scene in scenes):
            artifacts.add("clean_clips")
    characters = project.get("characters", [])
    if isinstance(characters, list) and characters:
        artifacts.add("character_bible")
    if project.get("story_plan"):
        artifacts.add("story_plan")
    if project.get("storyboard"):
        artifacts.add("storyboard")
    if project.get("keyframes"):
        artifacts.add("keyframes")
    if project.get("color_frames"):
        artifacts.add("color_frames")
    if project.get("motion_clips"):
        artifacts.add("motion_clips")
    if project.get("audio_tracks"):
        artifacts.add("audio_tracks")
    if project.get("assembled_video"):
        artifacts.add("assembled_video")
    if project.get("qa_report"):
        artifacts.add("qa_report")
    return artifacts


def build_production_plan(project: dict) -> dict:
    """Return a deterministic plan with explicit prerequisites and review gates."""
    if not isinstance(project, dict) or not project.get("id"):
        raise ValueError("Project document and project ID are required")

    available = _available_artifacts(project)
    stages = []
    for stage in STAGES:
        missing = [item for item in stage["requires"] if item not in available]
        stages.append({
            **stage,
            "requires": list(stage["requires"]),
            "outputs": list(stage["outputs"]),
            "prerequisites_met": not missing,
            "missing_inputs": missing,
            "execution_status": "not_executed",
            "review_status": "required_before_next_stage" if stage["approval_checkpoint"] else "not_required",
        })

    data = {
        "workflow_version": WORKFLOW_VERSION,
        "project_id": str(project["id"]),
        "mode": "plan_only",
        "available_artifacts": sorted(available),
        "stage_count": len(stages),
        "human_review_policy": "approval checkpoints are advisory in this preview; no stage is executed or approved here",
        "stages": stages,
    }
    return {**data, "plan_sha256": canonical_hash(data)}
