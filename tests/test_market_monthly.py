import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from research.market_regime import monthly


def test_month_boundary_and_partial_month_are_explicit():
    now = datetime(2027, 1, 2, tzinfo=timezone.utc)
    assert monthly.report_period(now=now) == "2026-12"
    with pytest.raises(ValueError, match="incomplete"):
        monthly.report_period("2027-01", now=now)
    assert monthly.report_period("2027-01", now=now, allow_partial=True) == "2027-01"
    with pytest.raises(ValueError, match="Future"):
        monthly.report_period("2027-02", now=now, allow_partial=True)
    with pytest.raises(ValueError, match="YYYY-MM"):
        monthly.report_period("2026-13", now=now)


def test_lock_prevents_overlapping_database_refreshes(tmp_path):
    lock = tmp_path / "lock"
    with monthly.run_lock(lock):
        with pytest.raises(RuntimeError, match="already active"):
            with monthly.run_lock(lock):
                pytest.fail("Second writer entered")
    with monthly.run_lock(lock):
        pass


def test_refresh_series_come_from_selected_universe_not_old_etf_list():
    rows = {"instruments": [{"price_series_id": "SELECTED.adj_close", "fx_series_id": "FX.selected"}],
            "benchmark": {"price_series_id": "SPY.adj_close"}}
    series = monthly.required_series(rows)
    assert "SELECTED.adj_close" in series and "FX.selected" in series
    assert "SPX.close" in series
    assert "QQQ.adj_close" not in series


def test_child_command_uses_argv_not_shell_and_propagates_failure(tmp_path, monkeypatch):
    captured = {}
    def execute(argv, **kwargs):
        captured.update(argv=argv, **kwargs)
        return type("Result", (), {"returncode": 3})()
    monkeypatch.setattr(monthly.subprocess, "run", execute)
    with pytest.raises(RuntimeError, match="exit 3"):
        monthly.run_command(["{python}", "a path with spaces", "{run_dir}"], tmp_path / "stage.log",
                            values={"python": "python", "run_dir": str(tmp_path)})
    assert captured["argv"][1] == "a path with spaces"
    assert not captured.get("shell")


def test_asof_snapshot_rejects_later_learned_inputs_and_fixture_substitution(tmp_path):
    asof = "2026-12-02T10:00:00+00:00"
    proof = tmp_path / "live_consumed_inputs.parquet"
    def write(known):
        pd.DataFrame({"series_id": ["SPX.close"], "known_at": [known],
                      "usable_ts": ["2026-12-02T05:00:00Z"]}).to_parquet(proof)
        receipt = {"as_of": asof, "synthetic": False, "status": "available", "stale": False,
                   "regime": "GOLDILOCKS", "detector_version": "1.2", "semantics": "1.2-S1",
                   "consumed_inputs_sha256": monthly.digest(proof)}
        monthly.write_json(tmp_path / "live_snapshot.json", receipt)
        return receipt
    write("2026-12-02T09:00:00Z")
    assert monthly.validate_snapshot(tmp_path, asof)["regime"] == "GOLDILOCKS"
    write("2026-12-02T11:00:00Z")
    with pytest.raises(ValueError, match="Look-ahead"):
        monthly.validate_snapshot(tmp_path, asof)
    r = write("2026-12-02T09:00:00Z")
    r["synthetic"] = True
    monthly.write_json(tmp_path / "live_snapshot.json", r)
    with pytest.raises(ValueError, match="synthetic"):
        monthly.validate_snapshot(tmp_path, asof)


def test_failed_stage_preserves_last_good_report_and_archives_error(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    (out / "latest.pdf").write_bytes(b"LAST SUCCESS")
    universe = tmp_path / "universe.json"
    monthly.write_json(universe, {"instruments": [], "benchmark": {}})
    approval = tmp_path / "approvals.json"
    monthly.write_json(approval, {})
    config = {"output": str(out), "universe": str(universe), "approvals": str(approval),
              "accepted_diagnostic": str(tmp_path), "snapshot_command": ["missing"], "report_command": ["missing"]}
    monkeypatch.setattr(monthly, "readiness", lambda c: [])
    def fail(*args, **kwargs):
        raise RuntimeError("source failure")
    monkeypatch.setattr(monthly, "run_command", fail)
    with pytest.raises(RuntimeError, match="source failure"):
        monthly.run_monthly(config, month="2026-11", offline=True)
    assert (out / "latest.pdf").read_bytes() == b"LAST SUCCESS"
    statuses = list(out.glob("2026-11/*/status.json"))
    assert len(statuses) == 1
    assert json.loads(statuses[0].read_text())["status"] == "failed"
    assert not (out / "latest.json").exists()


def test_completed_month_requires_explicit_new_revision(tmp_path, monkeypatch):
    status = tmp_path / "2026-11" / "prior" / "status.json"
    status.parent.mkdir(parents=True)
    monthly.write_json(status, {"status": "complete"})
    monkeypatch.setattr(monthly, "readiness", lambda c: [])
    with pytest.raises(ValueError, match="already has a complete"):
        monthly.run_monthly({"output": str(tmp_path)}, month="2026-11")


def test_setup_check_is_read_only_and_explicit(tmp_path, monkeypatch, capsys):
    config = tmp_path / "config.json"
    monthly.write_json(config, {})
    monkeypatch.setattr(monthly, "readiness", lambda c: ["live exporter not connected"])
    before = set(tmp_path.iterdir())
    assert monthly.main(["--config", str(config), "--check", "--month", "2026-01"]) == 2
    assert set(tmp_path.iterdir()) == before
    assert json.loads(capsys.readouterr().out)["ready"] is False
