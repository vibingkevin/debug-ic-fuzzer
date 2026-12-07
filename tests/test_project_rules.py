"""Enforce the replay rules for the first migrated external project."""

import itertools
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_nytimes_project_rules():
    workflow_path = ".github/workflows/nytimes-kmp.yml"
    workflow = yaml.safe_load((ROOT / workflow_path).read_text())
    # PyYAML's YAML 1.1 loader interprets the unquoted Actions key "on" as True.
    paths = workflow[True]["pull_request"]["paths"]
    assert workflow_path in paths
    project_paths = {
        "configs/nytimes-kmp.yaml": (":app:compose:linkDebugFrameworkIosArm64", "latest"),
        "configs/nytimes-kmp-legacy.yaml": (":app:linkDebugFrameworkIosArm64", "6cf7d406500a91ee3e195faf78f3383230e628e1"),
    }
    for project_path, (task, end_commit) in project_paths.items():
        assert project_path in paths
        project = yaml.safe_load((ROOT / project_path).read_text())
        for index, arg in enumerate(project["gradle_args"]):
            if arg == "-I":
                script = project["gradle_args"][index + 1].replace("{config_dir}/", "configs/")
                assert (ROOT / script).is_file()
                assert script in paths
        assert project["task"] == task
        assert project["end_commit"] == end_commit
    assert "configs/compilers-2.4.21-9267.yaml" in paths
    job = workflow["jobs"]["replay"]
    matrix = job["strategy"]["matrix"]["include"]
    assert matrix == [
        {"range": "legacy", "project": "configs/nytimes-kmp-legacy.yaml"},
        {"range": "current", "project": "configs/nytimes-kmp.yaml"},
    ]
    replay = next(step["run"] for step in job["steps"] if step.get("name") == "Replay full range")
    assert '"$PROJECT"' in replay
    assert "--start-at" not in replay
    assert "--commit-count" not in replay


def test_feed_flow_project_rules():
    workflow_path = ".github/workflows/feed-flow.yml"
    project_path = "configs/feed-flow.yaml"
    workflow = yaml.safe_load((ROOT / workflow_path).read_text())
    project = yaml.safe_load((ROOT / project_path).read_text())
    paths = workflow[True]["pull_request"]["paths"]
    for dependency in (workflow_path, project_path, "configs/compilers-2.4.21-9267.yaml"):
        assert dependency in paths
    for index, arg in enumerate(project["gradle_args"]):
        if arg == "-I":
            script = project["gradle_args"][index + 1].replace("{config_dir}/", "configs/")
            assert (ROOT / script).is_file()
            assert script in paths
    assert project["task"] == ":shared:linkDebugFrameworkIosArm64"
    assert project["end_commit"] == "latest"
    job = workflow["jobs"]["replay"]
    matrix = job["strategy"]["matrix"]["include"]
    start_at = [page["start_at"] for page in matrix]
    assert start_at == [0, 325, 650]
    assert [page for page in matrix if page.get("guard")] == [{"start_at": 650, "guard": True}]
    replay = next(step["run"] for step in job["steps"] if step.get("name") == "Replay page")
    assert "--commit-count 325" in replay


def test_animeko_project_rules():
    workflow_path = ".github/workflows/animeko.yml"
    project_path = "configs/animeko-openani.yaml"
    init_script = "configs/animeko-reproducible.init.gradle"
    workflow = yaml.safe_load((ROOT / workflow_path).read_text())
    project = yaml.safe_load((ROOT / project_path).read_text())
    paths = workflow[True]["pull_request"]["paths"]
    for dependency in (workflow_path, project_path, init_script, "configs/compilers-2.4.21-9267.yaml"):
        assert dependency in paths
    assert (ROOT / init_script).is_file()
    for index, arg in enumerate(project["gradle_args"]):
        if arg == "-I":
            script = project["gradle_args"][index + 1].replace("{config_dir}/", "configs/")
            assert (ROOT / script).is_file()
            assert script in paths
    assert project["start_commit"] == "340a26eaf741e89265ec0ebf7b2511695d05e9d7"
    assert project["end_commit"] == "latest"
    assert project["task"] == ":app:shared:linkPodDebugFrameworkIosArm64"
    job = workflow["jobs"]["replay"]
    matrix = job["strategy"]["matrix"]["include"]
    assert [page["start_at"] for page in matrix] == [0, 15, 30, 45, 60, 75, 90, 100, 110, 115, 120, 130, 140, 145, 150, 155, 160, 165, 170, 175, 180, 185, 190, 195, 200, 205, 210, 220, 230, 235, 240, 245, 250, 255, 265, 270, 275, 283]
    assert [page for page in matrix if page.get("guard")] == [{"start_at": 283, "commit_count": 5, "guard": True}]
    pages = [page for page in matrix if not page.get("guard")]
    assert sum(page["commit_count"] for page in pages) == 283
    assert all(page["commit_count"] % 5 == 0 for page in pages[:-1])
    assert pages[-1]["commit_count"] == 8
    for current, following in itertools.pairwise(pages):
        assert current["start_at"] + current["commit_count"] == following["start_at"]
    replay = next(step["run"] for step in job["steps"] if step.get("name") == "Replay page")
    assert "--commit-count" in replay
    assert '"$COMMIT_COUNT"' in replay
