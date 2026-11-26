import json
from pathlib import Path

import pandas as pd
import pytest

from research.market_regime import monthly_delivery as delivery
from research.market_regime.marketregime import classify
from research.market_regime.monthly import main
from test_market_regime import panel, schedule, small_spec


def test_feature_event_cache_is_exact_across_exclusions_without_module_patching(panel, schedule, small_spec, monkeypatch):
    from research.market_regime import marketregime
    cases = [(), ("SPX.close",), ("IXIC.close",), ("US.TREASURY.CMT.10Y",)]
    expected = {case: marketregime.detect(panel, schedule, small_spec, exclude=case) for case in cases}
    actual_function = marketregime.detect
    original = marketregime.native_events
    calls = []
    def count(*args, **kwargs):
        calls.append(args[1])
        return original(*args, **kwargs)
    monkeypatch.setattr(marketregime, "native_events", count)
    cached = delivery.cached_detector()
    for case in cases:
        actual = cached(panel, schedule, small_spec, exclude=case)
        for name in ("labels", "features", "aligned_features"):
            pd.testing.assert_frame_equal(actual[name], expected[case][name])
    assert len(calls) == 10  # full feature set once, not once per sensitivity
    assert marketregime.detect is actual_function
    assert marketregime.native_events is count  # no production-module monkeypatch


def test_monthly_state_reconstruction_does_not_reset_five_day_persistence():
    dates = pd.bdate_range("2026-01-01", periods=75)
    scores = pd.DataFrame({"G": [1.] * 70 + [-1.] * 5, "I": -1., "S": 0.,
                           "G_mean63": 1., "active_input_identities": [
                               json.dumps({"g_spx": str(n)}) for n in range(75)]}, index=dates)
    anchor = classify(scores.iloc[:70])
    combined = delivery.combine_scores(anchor, scores.iloc[70:])
    assert list(combined.regime.iloc[-5:]) == ["GOLDILOCKS"] * 4 + ["EARLY_RECESSION"]
    pd.testing.assert_series_equal(combined.regime.iloc[:70], anchor.regime)


def test_extension_cannot_rewrite_accepted_dates():
    dates = pd.bdate_range("2026-01-01", periods=3)
    anchor = pd.DataFrame({"regime": "GOLDILOCKS"}, index=dates)
    with pytest.raises(ValueError, match="follow"):
        delivery.combine_scores(anchor, anchor.iloc[-1:])


def test_month_end_caps_performance_but_live_cutoff_stays_actual_run_time():
    index = pd.to_datetime(["2026-10-30", "2026-11-02", "2026-11-25"])
    schedule = pd.DataFrame({"close": pd.to_datetime([
        "2026-10-30T20:00Z", "2026-11-02T21:00Z", "2026-11-25T21:00Z"])}, index=index)
    cutoff = pd.Timestamp("2026-11-25T20:00Z")
    assert delivery.performance_end("2026-10", cutoff, schedule) == index[0]
    assert delivery.performance_end("2026-11", cutoff, schedule) == index[1]


def test_monthly_readiness_does_not_require_investment_approval(tmp_path, monkeypatch, capsys):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"backend": "actual-research"}))
    monkeypatch.setattr(delivery, "setup_issues", lambda config: [])
    assert main(["--config", str(p), "--check"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ready"] is True and "not investment" in out["scope"]


def test_one_command_publishes_only_successful_run_and_revisions_are_immutable(tmp_path, monkeypatch):
    monkeypatch.setattr(delivery, "PACKAGE", tmp_path)
    config = {"output": str(tmp_path / "reports")}
    for key in ("inventory", "identity_review", "measurement_record", "ranking_config"):
        p = tmp_path / f"{key}.json"; p.write_text("{}")
        config[key] = str(p)
    convention = tmp_path / "convention.md"
    convention.write_text("Frozen convention fixture")
    config["performance_convention"] = str(convention)
    config["reviewed_hashes"] = {"performance_convention": delivery.digest(convention)}
    monkeypatch.setattr(delivery, "setup_issues", lambda config: [])
    called = []
    monkeypatch.setattr(delivery, "refresh", lambda *args: called.append("refresh"))
    def build(config, directory, month, cutoff, **kwargs):
        called.append("report")
        (directory / "report.pdf").write_bytes(b"ACTUAL-TEST-FIXTURE")
        return {"status": "empirical", "synthetic": False, "as_of": cutoff.isoformat()}
    monkeypatch.setattr(delivery, "build_report", build)
    monkeypatch.setattr(delivery, "check_pdf", lambda *args: called.append("validate"))
    first = delivery.run(config, month="2026-11")
    assert called == ["refresh", "report", "validate"]
    assert (first / "SEALED.json").exists()
    assert (first / "performance_spec.json").is_file()
    assert (first / "convention.md").read_bytes() == convention.read_bytes()
    latest = Path(config["output"]) / "latest.pdf"
    assert latest.read_bytes() == b"ACTUAL-TEST-FIXTURE"
    final = tmp_path / "final_report/report_final.pdf"
    assert final.read_bytes() == b"ACTUAL-TEST-FIXTURE"
    def failure(*args):
        raise RuntimeError("Provider unavailable")
    monkeypatch.setattr(delivery, "refresh", failure)
    with pytest.raises(RuntimeError, match="Provider unavailable"):
        delivery.run(config, month="2026-11")
    assert latest.read_bytes() == b"ACTUAL-TEST-FIXTURE"
    assert final.read_bytes() == b"ACTUAL-TEST-FIXTURE"
    assert json.loads((Path(config["output"]) / "latest.json").read_text())["status"] == "complete"
    statuses = [json.loads(p.read_text())["status"] for p in Path(config["output"]).glob("2026-11/*/status.json")]
    assert sorted(statuses) == ["complete", "failed"]
