from __future__ import annotations

import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest


def _load_module():
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    return importlib.import_module("report_canonical_category_targets")


def _write_shard(root: Path) -> None:
    root.mkdir()
    (root / "00.json").write_text(
        json.dumps(
            {
                "skills": [
                    {"name": "canonical", "category": "development"},
                    {"name": "legacy", "category": "docs"},
                    {"name": "review", "category": "applied"},
                    {"name": "unknown", "category": "surprise"},
                ]
            }
        ),
        encoding="utf-8",
    )


def test_reports_canonical_legacy_review_and_unknown_targets(tmp_path):
    reporter = _load_module()
    shards_dir = tmp_path / "shards"
    _write_shard(shards_dir)

    report = reporter.build_report(shards_dir)

    assert report["total_skills"] == 4
    assert report["target_category_counts"]["development"] == 1
    assert report["target_category_counts"]["documents"] == 1
    assert report["target_category_counts"]["review-required"] == 1
    assert report["target_category_counts"]["unknown"] == 1
    assert report["reason_counts"] == {
        "canonical": 1,
        "legacy_migration": 1,
        "legacy_review": 1,
        "unknown": 1,
    }


def _run_report(shards_dir, output):
    root = Path(__file__).resolve().parents[1]
    script = root / "scripts" / "report_canonical_category_targets.py"
    return subprocess.run(
        [
            sys.executable, str(script), "--registry-shards", str(shards_dir),
            "--output-json", str(output),
        ],
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("kind", ["missing", "file", "empty-directory"])
def test_cli_rejects_unavailable_shards(tmp_path, kind):
    shards = tmp_path / "shards"
    if kind == "file":
        shards.write_text("{}", encoding="utf-8")
    elif kind == "empty-directory":
        shards.mkdir()
    output = tmp_path / "report.json"
    result = _run_report(shards, output)

    assert result.returncode != 0
    assert str(shards) in result.stderr
    assert not output.exists()


@pytest.mark.parametrize(
    ("contents", "diagnostic"),
    [
        (b"[]", "skills list"),
        (b'{"skills": {}}', "skills list"),
        (b'{"skills": [{}, null]}', "skills[1]"),
        (b"{", "invalid UTF-8 JSON"),
        (b"\xff", "invalid UTF-8 JSON"),
    ],
)
def test_cli_rejects_bad_shard_without_replacing_report(tmp_path, contents, diagnostic):
    shards = tmp_path / "shards"
    _write_shard(shards)
    bad = shards / "01.json"
    bad.write_bytes(contents)
    output = tmp_path / "report.json"
    previous = b'{"total_skills": 17}\n'
    output.write_bytes(previous)

    result = _run_report(shards, output)

    assert result.returncode != 0
    assert str(bad) in result.stderr
    assert diagnostic in result.stderr
    assert output.read_bytes() == previous


def test_cli_accepts_explicitly_empty_skills(tmp_path):
    shards = tmp_path / "shards"
    shards.mkdir()
    (shards / "00.json").write_text('{"skills": []}', encoding="utf-8")
    output = tmp_path / "report.json"

    result = _run_report(shards, output)

    assert result.returncode == 0, result.stderr
    assert json.loads(output.read_text(encoding="utf-8"))["total_skills"] == 0
