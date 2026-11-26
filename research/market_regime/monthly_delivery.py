"""Operational monthly reporting for the reviewed, partial actual research universe."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import shutil
import traceback
import types
import uuid

import pandas as pd

from .monthly import digest, resolve, run_lock, write_json
from .run import PACKAGE, ROOT, sha256, verify_run
from .performance_run import DIAGNOSTIC


def setup_issues(config):
    issues = []
    paths = ("inventory", "source_acquisition", "identity_review", "measurement_record",
             "ranking_config", "reviewed_report")
    for key in paths:
        if not config.get(key) or not resolve(config[key]).exists():
            issues.append(f"Missing {key}: {config.get(key)}")
    for name in ("pypdf", "fitz", "exchange_calendars", "matplotlib", "duckdb"):
        if importlib.util.find_spec(name) is None:
            issues.append(f"Missing dependency {name}; use the project monthly environment")
    try:
        verify_run(DIAGNOSTIC)
        for name in ("spec.py", "data.py", "marketregime.py", "run.py"):
            if digest(PACKAGE / name) != digest(DIAGNOSTIC / "code/research/market_regime" / name):
                issues.append(f"Reviewed detector changed: {name}")
        if config.get("reviewed_report") and resolve(config["reviewed_report"]).is_dir():
            verify_run(resolve(config["reviewed_report"]))
        if config.get("inventory") and resolve(config["inventory"]).is_file():
            inv = json.loads(resolve(config["inventory"]).read_text())
            main = [r for r in inv["candidates"] if r["list_role"] == "main_candidate"]
            if len(main) != 38:
                issues.append("Research scope changed; review its mapping before monthly continuation")
            reference = resolve(config["reviewed_report"]) / "inventory.json"
            if reference.exists() and digest(reference) != digest(resolve(config["inventory"])):
                issues.append("Instrument inventory differs from reviewed research scope")
        for key, expected in config.get("reviewed_hashes", {}).items():
            if not config.get(key) or digest(resolve(config[key])) != expected:
                issues.append(f"Reviewed methodology changed: {key}; record a reviewed configuration revision")
        for name, expected in config.get("reviewed_code_hashes", {}).items():
            if digest(PACKAGE / name) != expected:
                issues.append(f"Reviewed performance code changed: {name}")
    except (OSError, ValueError, KeyError) as error:
        issues.append(str(error))
    return issues


def performance_end(month, cutoff, schedule):
    """Month-to-date when current; exact month-end when a completed month is selected."""
    limit = min(pd.Period(month, freq="M").end_time.normalize(), cutoff.tz_localize(None).normalize())
    eligible = schedule[(schedule.index <= limit) & (schedule["close"] < cutoff)]
    if eligible.empty:
        raise ValueError("No completed market session in the requested history")
    return eligible.index[-1]


def combine_scores(anchor, extension):
    """Preserve accepted prefix, reconstruct intervening sessions, carry states without fake gaps."""
    from .marketregime import classify
    if extension.empty:
        return anchor.copy()
    if extension.index[0] <= anchor.index[-1] or extension.index.has_duplicates:
        raise ValueError("Monthly extension must follow the accepted dated prefix")
    scores = pd.concat([anchor, extension]).copy()
    ids = scores.active_input_identities.fillna("{}").map(lambda value: json.dumps(
        {k: v for k, v in json.loads(value).items() if k.startswith("g_")}, sort_keys=True))
    observed = ids.ne(ids.shift()) & scores.G.notna()
    native = scores.loc[observed, "G"]
    scores["G_mean63"] = native.rolling(63, min_periods=63).mean().reindex(scores.index).ffill()
    result = classify(scores)
    # Historical published labels remain immutable, even if providers restated inputs.
    pd.testing.assert_frame_equal(result.loc[anchor.index, ["regime", "stressed"]],
                                  anchor[["regime", "stressed"]], check_dtype=False)
    return result


def cached_detector():
    """Reuse pure feature events across exclusions without patching the accepted module.

    The function executes the original detector bytecode with a private globals
    dictionary. Only native_events lookup is memoised; inputs, arithmetic,
    ordering and states are unchanged. Keep frames alive to prevent id reuse.
    """
    from . import marketregime
    from .spec import DetectorSpec
    cache, frames = {}, {}
    def events(versions, name, inputs, spec=DetectorSpec(), **kwargs):
        frames[id(versions)] = versions
        key = (id(versions), name, tuple(inputs), spec, tuple(sorted(kwargs.items())))
        if key not in cache:
            cache[key] = marketregime.native_events(versions, name, inputs, spec, **kwargs)
        return cache[key]
    original = marketregime.detect
    implementation = types.FunctionType(original.__code__, {**original.__globals__, "native_events": events},
                                        original.__name__, original.__defaults__, original.__closure__)
    implementation.__kwdefaults__ = dict(original.__kwdefaults__ or {})
    return implementation


def extend_labels(anchor, versions, schedule, *, exclude=(), detector=None):
    if schedule.index[-1] <= anchor.index[-1]:
        return anchor.loc[anchor.index.intersection(schedule.index)].copy()
    from .marketregime import detect
    extension = (detector or detect)(versions, schedule, exclude=exclude)["labels"]
    extension = extension.loc[extension.index > anchor.index[-1]]
    return combine_scores(anchor, extension)


def refresh(config, directory):
    """Serial incremental central refresh; failure stops publication."""
    from macrodb import db, catalog
    from macrodb.ingest import Ingester
    from macrodb.registry import ProviderRegistry
    from macrodb.reports import write_reports
    from macrodb.settings import Settings, load_dotenv
    from macrodb.silver import SilverBuilder
    from .spec import DetectorSpec
    load_dotenv()
    settings = Settings()
    registry = ProviderRegistry.from_yaml(settings.providers_yaml)
    inv = json.loads(resolve(config["inventory"]).read_text())
    selected = [r for r in inv["candidates"] if r["list_role"] == "main_candidate"]
    series = [f"UCITS_{r['candidate_id']}.{field}" for r in selected for field in ("close", "adj_close")]
    series += [s.series_id for s in DetectorSpec().inputs if s.role == "detector"]
    series += ["US.TBILL.3M.DISCOUNT", "SPY.adj_close"]
    providers = ["yahoo", "fred"]
    if config.get("own_currency"):
        from .cash_data import SOURCES
        from .etoro_acquisition import verified_snapshot
        _, records = verified_snapshot(resolve(config["etoro_snapshot"]))
        series += list(SOURCES)
        series += [f"ETORO_{key}.{field}" for key in records for field in ("open", "high", "low", "close", "volume")]
        providers += ["ecb", "etoro"]
    if config.get("initial_price_baseline"):
        series = [s.series_id for s in DetectorSpec().inputs if s.role == "detector"] + ["US.TBILL.3M.DISCOUNT"]
        providers = ["yahoo", "fred"]
    series = sorted(set(series))
    con = db.connect(settings)
    try:
        catalog.sync_all(con, settings, registry)
        result = Ingester(con, settings, registry).run(series, providers,
                   "incremental", True, note="Monthly actual research refresh; serial central writer")
        write_json(directory / "refresh.json", result)
        if result.get("errors") or result.get("ok") != result.get("tasks"):
            raise RuntimeError("Central refresh reported source failures; last published report retained")
        write_json(directory / "silver.json", SilverBuilder(con).build(series))
        list(write_reports(con, directory / "quality", series))
    finally:
        con.close()


def source_snapshot(config, directory, cutoff):
    """Recheck exact-line archived metadata after refresh; no quote-currency guessing."""
    from macrodb import MacroDB
    from .actual_run import research_instruments
    out = directory / "acquisition"
    out.mkdir()
    original = resolve(config["source_acquisition"])
    metadata = json.loads((original / "source_metadata.json").read_text())
    inv = json.loads(resolve(config["inventory"]).read_text())
    review = json.loads(resolve(config["identity_review"]).read_text())
    verified = {r["id"]: r for r in review["results"]}
    audit = {}
    db = MacroDB(read_only=True)
    try:
        for row in inv["candidates"]:
            if row["list_role"] != "main_candidate":
                continue
            key, symbol = row["candidate_id"], row["search_ticker"]
            response = db.con.execute(
                "SELECT response_id,fetched_at FROM prov_raw_response WHERE request_url=? AND fetched_at<? "
                "ORDER BY fetched_at DESC,response_id DESC LIMIT 1",
                ["https://query1.finance.yahoo.com/v8/finance/chart/" + symbol,
                 cutoff.tz_localize(None).to_pydatetime()]).fetchone()
            # BASE may vary across adapter versions: use its canonical URL.
            if not response:
                from macrodb.providers.yahoo import BASE
                response = db.con.execute(
                    "SELECT response_id,fetched_at FROM prov_raw_response WHERE request_url=? AND fetched_at<? "
                    "ORDER BY fetched_at DESC,response_id DESC LIMIT 1",
                    [BASE + "/" + symbol, cutoff.tz_localize(None).to_pydatetime()]).fetchone()
            if not response:
                raise ValueError(f"No archived exact-line source proof for {symbol}")
            payload = json.loads(db.raw_response(response[0]))["chart"]["result"][0]
            meta = payload["meta"]
            before = metadata[key]
            currency = "GBP" if meta.get("currency") in ("GBp", "GBX") else meta.get("currency")
            scale = 100 if meta.get("currency") in ("GBp", "GBX") else 1
            if (meta.get("symbol", "").upper() != symbol.upper() or currency != before["currency"] or
                    scale != before.get("quote_scale", 1) or
                    meta.get("instrumentType") != "ETF" or
                    meta.get("exchangeTimezoneName") != before["meta"].get("exchangeTimezoneName")):
                raise ValueError(f"Source identity/currency/clock changed: {symbol}; review needed")
            if key in verified and verified[key]["status"] != "verified":
                raise ValueError(f"Research identity not verified: {symbol}")
            metadata[key] = {**before, "meta": meta, "fetched_at": str(response[1]),
                             "verification_response_id": response[0]}
            events = payload.get("events", {})
            audit[key] = {"symbol": symbol, "response_id": response[0], "fetched_at": str(response[1]),
                          "dividend_events_in_response": len(events.get("dividends", {})),
                          "split_events_in_response": len(events.get("splits", {})),
                          "history_policy": "incremental central restated provider-adjusted series; no extra cashflows",
                          "issuer_cashflow_reconciliation": "not independently verified; limitation retained"}
    finally:
        db.close()
    write_json(out / "source_metadata.json", metadata)
    write_json(out / "corporate_actions_audit.json", audit)
    instruments, identities = research_instruments(inv, metadata, review,
        display_labels=resolve(config["display_labels"]) if config.get("display_labels") else None,
        own_currency=config.get("own_currency", False),
        circularity_record=json.loads(resolve(config["circularity_record"]).read_text())
        if config.get("own_currency") else None)
    return instruments, identities


def live_snapshot(directory, cutoff, *, detector=None):
    import exchange_calendars as xcals
    from .live_snapshot import save_live_snapshot, continue_state
    path = directory / "live_snapshot"
    summary = save_live_snapshot(path, cutoff)
    versions = pd.read_parquet(path / "inputs.parquet")
    if versions.empty or not all(pd.to_datetime(versions[col], utc=True).lt(cutoff).all()
                                 for col in ("live_available_ts", "first_seen_at")):
        raise ValueError("Consumed live history contains unknown or later-available source versions")
    anchor = pd.read_parquet(DIAGNOSTIC / "labels.parquet")
    full = xcals.get_calendar("XNYS", start="1950-01-01",
                              end=cutoff.tz_localize(None).normalize() + pd.Timedelta(days=20)).schedule
    assessment_session = pd.Timestamp(summary["assessment_session"])
    history_schedule = full.loc[anchor.index[0]:assessment_session].copy()
    history_schedule.attrs["age_calendar"] = full.index
    previous = history_schedule.loc[history_schedule.index < assessment_session]
    prior = extend_labels(anchor, versions, previous, detector=detector)
    current_schedule = pd.read_parquet(path / "schedule.parquet")
    current_schedule.attrs["age_calendar"] = full.index
    from .marketregime import detect
    current = continue_state(prior, (detector or detect)(versions, current_schedule)["labels"])
    if not bool(current.valid.iloc[0]):
        raise ValueError("Current regime unavailable under fixed live/stale-input rules; no new report published")
    summary.update(status="ASOF_ASSESSMENT", regime=str(current.regime.iloc[0]),
                   stressed=bool(current.stressed.iloc[0]), G=float(current.G.iloc[0]),
                   I=float(current.I.iloc[0]), S=float(current.S.iloc[0]), G_mean63=float(current.G_mean63.iloc[0]),
                   persistence_replay_policy="accepted prefix + reconstructed as-of-known intervening source sessions",
                   intervening_state_history_not_pit=True,
                   undefined_monitoring_gap_sessions=[],
                   historical_initialization_not_pit=True)
    joint = pd.concat([prior.regime, current.regime])
    summary["persisted_state_start"] = str(joint.index[joint.ne(joint.shift())][-1].date())
    summary["state_age_sessions"] = int(((full.index >= summary["persisted_state_start"]) &
                                          (full.index <= assessment_session)).sum())
    clean_prior = prior.copy(); clean_prior.attrs = {}
    clean_prior.to_parquet(path / "prior_scores.parquet")
    current.attrs = {}; current.to_parquet(path / "assessment.parquet")
    write_json(path / "summary.json", summary)
    return summary, versions, full, anchor


def build_report(config, directory, month, cutoff, *, offline=False):
    starting_code = {p.name: digest(p) for p in PACKAGE.glob("*.py")}
    from .actual_run import display_mapping
    from .analysis import analyze
    from .performance_data import load_central_inputs, risk_free_events
    from .performance_spec import Instrument, PerformanceSpec
    from .ranking import rank_candidates
    from .marketregime import detect
    from .one_page import write_one_page_v13
    instruments, identities = source_snapshot(config, directory, cutoff)
    write_json(directory / "research_universe.json", {
        "status": "owner_authorised_proposed_research_NOT_investment_approval",
        "instruments": [asdict(i) for i in instruments],
        "included_ids": list(identities.loc[identities.source_verified, "instrument_id"])})
    detector = cached_detector()
    print("Assessing current regime and reconstructing intervening daily states", flush=True)
    current, versions, full, anchor = live_snapshot(directory, cutoff, detector=detector)
    end = performance_end(month, cutoff, full)
    schedule = full.loc[anchor.index[0]:end].copy()
    schedule.attrs["age_calendar"] = full.index
    labels = extend_labels(anchor, versions, schedule, detector=detector)
    initial = resolve(config["initial_price_baseline"]) if config.get("initial_price_baseline") else None
    if initial:
        verify_run(initial)
        labels = pd.read_parquet(initial / "inputs/accepted_labels.parquet")
        schedule = pd.read_parquet(initial / "inputs/accepted_schedule.parquet")
        schedule.attrs["age_calendar"] = pd.DatetimeIndex(pd.read_parquet(initial / "inputs/age_calendar.parquet").date)
    inputs = directory / "inputs"; inputs.mkdir()
    saved = schedule.copy(); saved.attrs = {}; saved.to_parquet(inputs / "schedule.parquet")
    labels.attrs = {}; labels.to_parquet(inputs / "historical_labels.parquet")
    benchmark = Instrument("SPY_BENCHMARK", "S&P 500 analytical benchmark", "Analytical benchmark", "US equity",
                          "fund_total_return", "SPY.adj_close", "USD", "XNYS", "1993-01-22", "2000-01-03",
                          provider="yahoo", role="benchmark", mapping_rule="xnys_clock", circularity="none",
                          close_time_source="exchange_calendars", timezone="America/New_York")
    print(f"Reading actual adjusted fund history through {end.date()}", flush=True)
    if initial:
        prices = {i.instrument_id: pd.read_parquet(initial / f"inputs/{i.instrument_id}_prices.parquet")
                  for i in (*instruments, benchmark)}
        provenance, fx = {}, {}
        for instrument in instruments:
            original = prices[instrument.instrument_id]
            excluded = original[original.observation_date < pd.Timestamp(instrument.listing_start)]
            if not excluded.empty:
                provenance[instrument.instrument_id + "_excluded_prelisting"] = excluded
            prices[instrument.instrument_id] = original[original.observation_date >= pd.Timestamp(instrument.listing_start)]
        shutil.copytree(initial / "inputs", inputs / "original_price_snapshot")
    else:
        prices, fx, provenance = load_central_inputs(instruments, benchmark, end=str(end.date()), as_of=cutoff)
    for key, frame in prices.items():
        frame.to_parquet(inputs / f"{key}_prices.parquet", index=False)
    for key, frame in provenance.items():
        frame.to_parquet(inputs / f"{key}_provenance.parquet", index=False)
    write_json(inputs / "benchmark.json", asdict(benchmark))
    identities["measured_first_observed"] = identities.instrument_id.map(
        {key: str(frame.observation_date.min()) for key, frame in prices.items()})
    identities["measured_last_observed"] = identities.instrument_id.map(
        {key: str(frame.observation_date.max()) for key, frame in prices.items()})
    identities.to_csv(directory / "identities.csv", index=False)
    rf = pd.read_parquet(initial / "inputs/risk_free.parquet") if initial else risk_free_events(versions)
    rf.to_parquet(inputs / "risk_free.parquet", index=False)
    age = schedule.attrs["age_calendar"]
    pd.DataFrame({"date": age}).to_parquet(inputs / "age_calendar.parquet", index=False)
    cash = rf
    if config.get("own_currency"):
        from .cash_data import load_cash
        from .price_panel import load_prices, descriptive_panel
        local, cash_frames, calendars = load_cash(cutoff)
        cash = {"USD": rf, **local}
        for key, frame in local.items():
            saved_cash = frame.copy(); saved_cash.attrs = {}
            saved_cash.to_parquet(inputs / f"cash_{key}.parquet", index=False)
        for key, frame in cash_frames.items():
            frame.to_parquet(inputs / f"{key}_cash_provenance.parquet", index=False)
        for key, calendar in calendars.items():
            pd.DataFrame({"date": calendar}).to_parquet(inputs / f"cash_calendar_{key}.parquet", index=False)
        ep, eprov, eidentities = load_prices(resolve(config["etoro_snapshot"]), cutoff)
        price_metrics, price_intervals = descriptive_panel(ep, labels, schedule)
        price_metrics.to_csv(directory / "price_metrics.csv", index=False)
        eidentities.to_csv(directory / "price_identities.csv", index=False)
        price_intervals.to_parquet(directory / "price_intervals.parquet", index=False)
        for key, frame in eprov.items():
            frame.to_parquet(inputs / f"ETORO_{key}_provenance.parquet", index=False)
    else:
        price_metrics = eidentities = None
    ready = tuple(i for i in instruments if identities.set_index("instrument_id").source_verified.loc[i.instrument_id])
    anchor_versions = pd.read_parquet(DIAGNOSTIC / "inputs.parquet")
    anchor_schedule = pd.read_parquet(DIAGNOSTIC / "xnys_schedule.parquet")
    anchor_schedule.attrs["age_calendar"] = full.index
    cache = {}
    exclusion_files = []
    def excluded_labels(excluded):
        key = tuple(sorted(excluded))
        if key not in cache:
            print("Source-family sensitivity:", ", ".join(key), flush=True)
            old = detector(anchor_versions, anchor_schedule, exclude=key)["labels"]
            cache[key] = old if initial else extend_labels(old, versions, schedule, exclude=key, detector=detector)
            out = cache[key].copy(); out.attrs = {}
            out.to_parquet(inputs / ("excluded_%02d.parquet" % len(cache)))
            exclusion_files.append({"sources": key, "file": "excluded_%02d.parquet" % len(cache)})
            write_json(inputs / "exclusion_specs.json", exclusion_files)
        return cache[key]
    results = {}
    for lag in (0, 1):
        print(f"Actual conditional performance: execution sensitivity {lag}", flush=True)
        result = analyze(ready, prices, fx, labels, schedule, cash, age, benchmark,
                         prices[benchmark.instrument_id], relabel=excluded_labels,
                         spec=replace(PerformanceSpec(), extra_execution_sessions=lag))
        suffix = "" if lag == 0 else "_lag1"
        for name, frame in result.items():
            if name == "intervals":
                frame.to_parquet(directory / f"{name}{suffix}.parquet", index=False)
            else:
                frame.to_csv(directory / f"{name}{suffix}.csv", index=False)
        results[lag] = result
        if initial:
            old = pd.read_csv(initial / f"metrics{suffix}.csv", float_precision="round_trip")
            usd_ids = set(identities.loc[identities.currency.eq("USD"), "instrument_id"])
            def baseline(frame):
                return frame[frame.instrument_id.isin(usd_ids) & frame["sample"].eq("own_life") &
                             frame.variant.eq("base")].reset_index(drop=True).to_csv(index=False)
            if baseline(old) != baseline(result["metrics"]):
                raise AssertionError("Original 23 USD own-life primary metrics changed")
    tables = results[0]
    top, bottom, ranked = rank_candidates(tables["metrics"], identities, current["regime"])
    for name, frame in [("top_candidates", top), ("bottom_candidates", bottom), ("rankings", ranked)]:
        frame.to_csv(directory / f"{name}.csv", index=False)
    shortfall = "Fewer than ten eligible assets under the fixed evidence thresholds" if min(len(top), len(bottom)) < 5 else ""
    write_json(directory / "rankings.json", {"top": top[["instrument_id", "sharpe"]].to_dict("records"),
               "bottom": bottom[["instrument_id", "sharpe"]].to_dict("records"), "shortfall_reason": shortfall})
    for sample, overlay in [("common_window", "all"), ("own_life", "stressed" if current["stressed"] else "calm")]:
        _, _, sensitivity = rank_candidates(tables["metrics"], identities, current["regime"], sample=sample, overlay=overlay)
        sensitivity.to_csv(directory / f"ranking_{sample}_{overlay}.csv", index=False)
    if initial:
        write_json(directory / "primary_replay_verification.json", {
            "old_23_usd_own_life_base_values_exactly_identical_both_lags": True,
            "price_snapshot": str(initial), "accepted_labels_sha256": sha256(DIAGNOSTIC / "labels.parquet")})
    from .performance_plot import write_base_heatmaps
    write_base_heatmaps(directory / "plots", tables["metrics"], ready, run_id=directory.name)
    stress_rank = pd.read_csv(directory / ("ranking_own_life_" + ("stressed" if current["stressed"] else "calm") + ".csv"))
    stress_note = f"{len(stress_rank)} eligible; "
    if stress_rank.empty:
        stress_note += "no minimum-sample ordering available."
    else:
        overlap = len(set(top.instrument_id) & set(stress_rank.head(5).instrument_id))
        stress_note += f"{overlap}/{len(top)} primary highest-list names remain in its highest five."
    if starting_code != {p.name: digest(p) for p in PACKAGE.glob("*.py")}:
        raise ValueError("Shared performance code changed during computation; report not rendered")
    issues = setup_issues(config)
    if issues:
        raise ValueError("Frozen run configuration changed before rendering: " + "; ".join(issues))
    write_one_page_v13(directory / "report.pdf", labels, tables["metrics"], identities, current, top, bottom,
                      price_metrics=price_metrics, price_identities=eidentities, stress_note=stress_note)
    receipt = {"status": "empirical", "synthetic": False, "report_month": month, "as_of": cutoff.isoformat(),
               "history_end": str(end.date()), "regime": current["regime"], "stressed": current["stressed"],
               "eligible_ranked": len(ranked), "universe_count": len(instruments),
               "verified_measured": len(ready),
               "non_usd_excluded": int((identities.currency.ne("USD") & ~identities.source_verified).sum()),
               "indices": "unranked raw eToro price panel; funded commodity/currency indices unavailable", "offline": offline,
               "intervening_regime_history": "as-of-known reconstruction; not historical live/PIT signals",
               "investment_approval": False}
    write_json(directory / "delivery.json", receipt)
    return receipt


def check_pdf(directory):
    import fitz
    from .monthly import validate_delivery
    d = json.loads((directory / "delivery.json").read_text())
    validate_delivery(directory, month=d["report_month"], as_of=d["as_of"])
    pdf = fitz.open(directory / "report.pdf")
    page = pdf[0]
    for block in page.get_text("blocks"):
        rect = fitz.Rect(block[:4])
        if not page.rect.contains(rect):
            raise ValueError("PDF text extends outside page; last good report retained")
    page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False).save(directory / "report-preview.png")
    write_json(directory / "visual_checks.json", {"type": "automated PDF structural/bounds/render checks",
               "pages": len(pdf), "rendered": True, "text_within_page": True,
               "human_review": "baseline template reviewed; this monthly output not claimed human-reviewed"})
    pdf.close()


def seal_monthly(directory, receipt):
    """Use a monthly completion seal, not the diagnostic runner's M5-pending seal."""
    manifest = {**receipt, "status": "MONTHLY_ACTUAL_RESEARCH_COMPLETE_WITH_LIMITATIONS",
                "artifacts": {str(p.relative_to(directory)): digest(p)
                              for p in sorted(directory.rglob("*")) if p.is_file()}}
    write_json(directory / "manifest.json", manifest)
    write_json(directory / "SEALED.json", {"status": manifest["status"],
               "manifest_sha256": digest(directory / "manifest.json")})
    verify_run(directory)
    for path in directory.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    for path in sorted((p for p in directory.rglob("*") if p.is_dir()), reverse=True):
        path.chmod(0o555)
    directory.chmod(0o555)


def run(config, *, month, offline=False):
    issues = setup_issues(config)
    if issues:
        raise ValueError("Monthly setup incomplete:\n- " + "\n- ".join(issues))
    out = resolve(config["output"]); out.mkdir(parents=True, exist_ok=True)
    with run_lock(out / ".monthly.lock"):
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        directory = out / month / stamp; directory.mkdir(parents=True)
        status = {"status": "running", "month": month, "run_id": stamp, "offline": offline}
        write_json(directory / "status.json", status)
        print(f"Monthly run: {directory}", flush=True)
        try:
            from .performance_spec import PerformanceSpec
            write_json(directory / "config.json", config)
            write_json(directory / "performance_spec.json", PerformanceSpec().configuration())
            evidence_keys = dict.fromkeys(("inventory", "identity_review", "measurement_record",
                                           "ranking_config", "display_labels", *config.get("reviewed_hashes", {})))
            for key in evidence_keys:
                if not config.get(key):
                    continue
                shutil.copyfile(resolve(config[key]), directory / Path(config[key]).name)
            code = directory / "code"; code.mkdir()
            for source in PACKAGE.glob("*.py"):
                shutil.copyfile(source, code / source.name)
            if not offline:
                print("Refreshing required central sources (incremental, serial)", flush=True)
                refresh(config, directory)
            cutoff = pd.Timestamp.now(tz="UTC")
            write_json(directory / "cutoff.json", {"as_of": cutoff.isoformat()})
            receipt = build_report(config, directory, month, cutoff, offline=offline)
            check_pdf(directory)
            status.update(receipt)
            # receipt.status describes the data; workflow status remains complete.
            status["status"] = "complete"
            write_json(directory / "status.json", status)
            seal_monthly(directory, receipt)
            verify_run(directory)
            temporary = out / "latest.pdf.tmp"
            shutil.copyfile(directory / "report.pdf", temporary); os.replace(temporary, out / "latest.pdf")
            final = PACKAGE / "final_report"; final.mkdir(exist_ok=True)
            shutil.copyfile(directory / "report.pdf", final / "report_final.pdf.tmp")
            os.replace(final / "report_final.pdf.tmp", final / "report_final.pdf")
            write_json(out / "latest.json", {**status, "report": str(directory / "report.pdf")})
            print(f"REPORT READY: {out / 'latest.pdf'}", flush=True)
            return directory
        except Exception as error:
            status.update(status="failed", error=str(error))
            if not (directory / "SEALED.json").exists():
                write_json(directory / "status.json", status)
                (directory / "failure.log").write_text(traceback.format_exc())
            raise
