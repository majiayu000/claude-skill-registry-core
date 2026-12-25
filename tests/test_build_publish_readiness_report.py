from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path


def _load_module():
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    return importlib.import_module("build_publish_readiness_report")


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_publish_readiness_report_accepts_matching_artifacts(tmp_path):
    reporter = _load_module()
    _write_json(
        tmp_path / "docs" / "stats.json",
        {
            "archive_skill_md_count_raw": 199253,
            "archive_metadata_count_raw": 199253,
            "registry_skill_count_dedup": 157403,
            "categories": 42,
            "category_counts": [
                {"name": "development", "count": 10},
                {"name": "other", "count": 437},
            ],
        },
    )
    _write_json(
        tmp_path / "docs" / "categories" / "other" / "manifest.json",
        {"category": "other", "count": 437, "parts": []},
    )
    _write_json(
        tmp_path / "registry-manifest.json",
        {"total_count": 157403, "shards": [{"path": "registry-shards/000.json"}]},
    )
    _write_json(
        tmp_path / "provenance" / "merge-source.json",
        {"core_sha": "core123", "data_sha": "data123"},
    )
    _write_json(
        tmp_path / "provenance" / "publish-status.json",
        {"status": "passed", "checks": [{"name": "canary", "status": "passed"}]},
    )

    report = reporter.build_report(tmp_path)

    assert report["readiness"] == "ready"
    assert report["category_count"] == 437
    assert report["provenance"]["core_sha"] == "core123"
    assert report["publish_status"]["check_status_counts"] == {"passed": 1}
    assert report["error_count"] == 0


def test_publish_readiness_report_reports_count_mismatch(tmp_path):
    reporter = _load_module()
    _write_json(
        tmp_path / "docs" / "stats.json",
        {"category_counts": [{"name": "other", "count": 999}]},
    )
    _write_json(
        tmp_path / "docs" / "categories" / "other" / "manifest.json",
        {"category": "other", "count": 437},
    )
    _write_json(tmp_path / "registry-manifest.json", {"shards": []})
    _write_json(tmp_path / "provenance" / "merge-source.json", {})
    _write_json(tmp_path / "provenance" / "publish-status.json", {"status": "passed"})

    report = reporter.build_report(tmp_path)

    assert report["readiness"] == "not_ready"
    assert report["error_count"] == 1
    assert report["issues"][0]["code"] == "category-count-mismatch"


def _run_cli(root, output):
    script = Path(__file__).resolve().parents[1] / "scripts" / "build_publish_readiness_report.py"
    result = subprocess.run(
        [sys.executable, str(script), "--main-dir", str(root), "--output-json", str(output)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_cli_reports_invalid_artifact_roots_without_gating(tmp_path):
    inputs = (
        "docs/stats.json",
        "docs/categories/other/manifest.json",
        "registry-manifest.json",
        "provenance/merge-source.json",
        "provenance/publish-status.json",
    )
    for name in inputs:
        _write_json(tmp_path / name, {})
    output = tmp_path / "report.json"

    for name, invalid_value in zip(inputs, ([], None, 0, "unknown", False), strict=True):
        artifact = tmp_path / name
        _write_json(artifact, invalid_value)
        assert "Readiness: not_ready" in _run_cli(tmp_path, output)
        report = json.loads(output.read_text(encoding="utf-8"))
        assert report["readiness"] == "not_ready"
        assert report["error_count"] == 1
        (issue,) = report["issues"]
        assert (issue["code"], issue["path"]) == ("invalid-artifact-shape", str(artifact))
        _write_json(artifact, {})


def test_cli_writes_report_for_broken_artifacts(tmp_path):
    stats = tmp_path / "docs" / "stats.json"
    stats.parent.mkdir()
    stats.write_bytes(b"\xff")
    (tmp_path / "registry-manifest.json").mkdir()
    _write_json(tmp_path / "provenance" / "publish-status.json", {"status": "passed"})
    provenance = tmp_path / "provenance" / "merge-source.json"
    provenance.write_text("{", encoding="utf-8")
    output = tmp_path / "report.json"

    assert "Readiness: not_ready" in _run_cli(tmp_path, output)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["readiness"] == "not_ready"
    assert report["error_count"] == 4
    assert {
        Path(item["path"]).relative_to(tmp_path).as_posix(): item["code"]
        for item in report["issues"]
    } == {
        "docs/categories/other/manifest.json": "missing-artifact",
        "docs/stats.json": "invalid-json",
        "provenance/merge-source.json": "invalid-json",
        "registry-manifest.json": "unreadable-artifact",
    }


def test_build_report_collects_mixed_artifact_errors(tmp_path):
    reporter = _load_module()
    stats = tmp_path / "docs" / "stats.json"
    stats.parent.mkdir()
    stats.write_bytes(b"\xff")
    (tmp_path / "registry-manifest.json").mkdir()
    _write_json(tmp_path / "provenance" / "publish-status.json", False)
    provenance = tmp_path / "provenance" / "merge-source.json"
    provenance.write_text("{", encoding="utf-8")

    report = reporter.build_report(tmp_path)

    assert report["readiness"] == "not_ready"
    assert report["error_count"] == 5
    assert all(issue["severity"] == "error" for issue in report["issues"])
    assert {
        Path(issue["path"]).relative_to(tmp_path).as_posix(): issue["code"]
        for issue in report["issues"]
    } == {
        "docs/categories/other/manifest.json": "missing-artifact",
        "docs/stats.json": "invalid-json",
        "provenance/merge-source.json": "invalid-json",
        "provenance/publish-status.json": "invalid-artifact-shape",
        "registry-manifest.json": "unreadable-artifact",
    }
