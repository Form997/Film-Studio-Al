from studio.production_workflow import build_production_plan


def test_empty_project_has_explicit_missing_inputs_and_no_execution():
    plan = build_production_plan({"id": "project-1", "script": "", "scenes": [], "characters": []})

    assert plan["mode"] == "plan_only"
    assert plan["stage_count"] == 10
    assert plan["stages"][0]["missing_inputs"] == ["script"]
    assert all(stage["execution_status"] == "not_executed" for stage in plan["stages"])
    assert plan["stages"][2]["review_status"] == "required_before_next_stage"


def test_project_artifacts_unlock_only_their_matching_prerequisites():
    project = {
        "id": "project-2",
        "script": "A short original story.",
        "scenes": [{"id": "scene-1", "description": "A character enters."}],
        "characters": [{"id": "char-1", "name": "Original character"}],
    }
    plan = build_production_plan(project)
    stages = {stage["id"]: stage for stage in plan["stages"]}

    assert stages["story"]["prerequisites_met"] is True
    assert stages["cast"]["prerequisites_met"] is True
    assert stages["storyboard"]["prerequisites_met"] is True
    assert stages["keyframes"]["prerequisites_met"] is True
    assert stages["color"]["prerequisites_met"] is False
    assert stages["motion"]["missing_inputs"] == ["color_frames"]
    assert stages["assembly"]["missing_inputs"] == ["clean_clips"]


def test_plan_hash_is_stable_for_same_project():
    project = {"id": "project-3", "script": "Same story", "scenes": [], "characters": []}

    assert build_production_plan(project)["plan_sha256"] == build_production_plan(project)["plan_sha256"]


def test_invalid_project_shape_is_rejected():
    try:
        build_production_plan([])
    except ValueError as exc:
        assert "Project document" in str(exc)
    else:
        raise AssertionError("Invalid project should be rejected")
