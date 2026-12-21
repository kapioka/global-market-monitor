from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

import pytest
import schedule
import yaml

from project import main as monitor_main
from project.scheduler import run_scheduler

ROOT = Path(__file__).resolve().parents[2]


def test_scheduler_keeps_next_run_after_startup_and_scheduled_failures(monkeypatch, caplog):
    scheduler = schedule.Scheduler()
    monkeypatch.setattr("project.scheduler.schedule.Scheduler", lambda: scheduler)
    invocations = 0

    def job():
        nonlocal invocations
        invocations += 1
        if invocations < 3:
            raise OSError("simulated report failure")

    def tick(_seconds):
        scheduled_job = scheduler.jobs[0]
        assert scheduled_job.next_run > datetime.now()
        if invocations == 3:
            raise KeyboardInterrupt
        scheduled_job.next_run = datetime.now() - timedelta(seconds=1)

    monkeypatch.setattr("project.scheduler.time.sleep", tick)
    global_jobs = list(schedule.default_scheduler.jobs)
    with caplog.at_level(logging.ERROR), pytest.raises(KeyboardInterrupt):
        run_scheduler(job, hour=7, minute=30, run_immediately=True)

    assert invocations == 3
    assert len(scheduler.jobs) == 1
    assert schedule.default_scheduler.jobs == global_jobs
    assert sum("next scheduled run remains active" in rec.getMessage() for rec in caplog.records) == 2


def test_sample_cli_does_not_replace_latest_report_or_history(tmp_path):
    config = yaml.safe_load((ROOT / "project" / "config.yaml").read_text(encoding="utf-8"))
    config["scheduler"]["enabled"] = True
    config["risk_line_recalibration"].update(refresh_drift_on_run=False, auto_generate_proposal=False, generate_on_drift_review=False)
    for key in config["paths"]:
        config["paths"][key] = str(tmp_path / key)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    reports = Path(config["paths"]["reports_dir"])
    (reports / "history").mkdir(parents=True)
    sentinels = {reports / "report.html": "LIVE_HTML", reports / "history" / "report_20261218_073000.json": '{"live":true}'}
    for path, contents in sentinels.items():
        path.write_text(contents, encoding="utf-8")

    live_db = tmp_path / "live_hindenburg" / "state.sqlite3"
    result = subprocess.run(
        [sys.executable, str(ROOT / "project" / "main.py"), "--config", str(config_path), "--sample-only"],
        cwd=tmp_path,
        env={**os.environ, "HINDENBURG_OMEN_DB_PATH": str(live_db), "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        timeout=90,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    preview = next((tmp_path / ".tmp" / "sample_preview").glob("run-*/reports"))
    assert str(preview) in result.stdout
    summary = json.loads((preview / "report_summary.json").read_text(encoding="utf-8"))
    assert summary["data_source"] == "sample"
    assert not summary["data_reliability"]["decision_allowed"]
    assert not list((preview / "history").glob("report_*.*"))

    class ReportMarkup(HTMLParser):
        def __init__(self):
            super().__init__()
            self.has_heading = False
            self.section_ids: set[str] = set()

        def handle_starttag(self, tag, attrs):
            if tag == "h1":
                self.has_heading = True
            if tag == "section":
                identifier = dict(attrs).get("id")
                if identifier:
                    self.section_ids.add(identifier)

    for name, marker in (
        ("report.html", "daily-funds"),
        ("supplement_dashboard.html", "hindenburg-detail"),
    ):
        parser = ReportMarkup()
        parser.feed((preview / name).read_text(encoding="utf-8"))
        assert parser.has_heading
        assert marker in parser.section_ids
    assert all(path.read_text(encoding="utf-8") == contents for path, contents in sentinels.items())
    assert not list((tmp_path / "cache_dir").glob("*"))
    assert not live_db.exists()


def test_once_overrides_enabled_scheduler(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "argv", ["main.py", "--once"])
    monkeypatch.setattr(monitor_main, "load_config", lambda _path: {"scheduler": {"enabled": True}})
    monkeypatch.setattr(monitor_main, "run_with_backfill", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(monitor_main, "run_scheduler", lambda **kwargs: pytest.fail("one-shot must not start scheduler"))
    monitor_main.main()
    assert len(calls) == 1


@pytest.mark.skipif(sys.platform != "win32", reason="requires Windows cmd.exe")
@pytest.mark.parametrize("status", [0, 37])
def test_windows_launcher_returns_python_status(tmp_path, status):
    installation = tmp_path / "copy with spaces"
    project = installation / "project"
    project.mkdir(parents=True)
    launcher = installation / "run_main.bat"
    shutil.copyfile(ROOT / "run_main.bat", launcher)
    (project / "main.py").write_text(
        "import sys\nfrom pathlib import Path\n"
        "assert sys.argv[1:] == ['--once']\n"
        "assert Path.cwd() == Path(__file__).resolve().parent\n"
        f"raise SystemExit({status})\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", "call", str(launcher), "--run-once"],
        cwd=tmp_path,
        env={**os.environ, "GMM_PYTHON": sys.executable},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == status, result
    assert (b"Report generation completed." in result.stdout) == (status == 0)
