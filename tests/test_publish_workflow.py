"""Exercise the actual workflow fallback step without deploying Pages."""

import json
import os
import subprocess
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def publish(tmp_path):
    workflow = yaml.safe_load((ROOT / ".github/workflows/daily-screen.yml").read_text())
    steps = workflow["jobs"]["screen"]["steps"]
    script = next(step["run"] for step in steps if step.get("id") == "publish")
    output = tmp_path / "output"
    result = subprocess.run(
        ["bash", "-e", "-c", script], cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": str(output)}, capture_output=True, text=True,
    )
    return result, output.read_text() if output.exists() else ""


def write_list(path, picks):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"picks": picks}))


def test_current_list_is_published(tmp_path):
    current = tmp_path / "site/data/latest.json"
    write_list(current, [{"symbol": "NOW"}])
    write_list(tmp_path / "history/2026-11-30.json", [{"symbol": "OLD"}])
    result, output = publish(tmp_path)
    assert result.returncode == 0
    assert output == "fell_back=no\n"
    assert json.loads(current.read_text())["picks"][0]["symbol"] == "NOW"


def test_fallback_skips_empty_and_corrupt_history(tmp_path):
    current = tmp_path / "site/data/latest.json"
    write_list(current, [])
    write_list(tmp_path / "history/2026-11-27.json", [{"symbol": "OLD"}])
    write_list(tmp_path / "history/2026-11-30.json", [])
    (tmp_path / "history/2026-12-01.json").write_text("{")
    result, output = publish(tmp_path)
    assert result.returncode == 0
    assert output == "fell_back=yes\n"
    assert "history/2026-11-27.json" in result.stdout
    assert json.loads(current.read_text())["picks"][0]["symbol"] == "OLD"


def test_no_usable_history_fails(tmp_path):
    write_list(tmp_path / "history/2026-11-30.json", [])
    result, output = publish(tmp_path)
    assert result.returncode != 0
    assert "nothing in history/" in result.stdout
    assert output == ""
