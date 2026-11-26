"""Owner-authorised proposed research, explicitly NOT an approved investment universe."""
import argparse
from dataclasses import asdict, replace
import importlib.metadata
import json
from pathlib import Path
import uuid

import pandas as pd

from .analysis import analyze
from .live_snapshot import save_live_snapshot
from .marketregime import detect
from .one_page import write_one_page
from .performance_data import load_central_inputs, risk_free_events
from .performance_run import DIAGNOSTIC, _parquet
from .performance_spec import Instrument, PerformanceSpec
from .ranking import rank_candidates
from .run import PACKAGE, ROOT, _json_bytes, _write, sha256, verify_run
from .spec import DetectorSpec

DIRECT = {
    "ETF01": ("SPX.close",), "ETF08": ("IXIC.close",),
    "ETF26": ("US.TREASURY.CMT.10Y",), "ETF27": ("US.TREASURY.CMT.10Y",),
    "ETF34": ("US.CREDIT.BAA10Y.SPREAD",), "ETF36": ("US.CREDIT.BAA10Y.SPREAD",),
}


def display_mapping(path):
    mapping = {}
    for line in Path(path).read_text().splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 3 and cells[0].startswith("ETF") and cells[0][3:].isdigit():
            mapping[cells[0]] = cells[2]
    return mapping


def identity_verified(check):
    return check.get("status") in {"verified", "verified_line_listing_start_null"}


def research_instruments(inventory, metadata, review, *, display_labels=None, own_currency=False,
                         circularity_record=None):
    labels = display_mapping(display_labels or ROOT / "docs/DISPLAY_LABELS.md")
    checks = {r["id"]: r for r in review["results"]}
    if own_currency:
        checks.update({r["id"]: r for r in review.get("non_usd_review", {}).get("results", [])})
        if circularity_record is None:
            raise ValueError("Convention v1.3 requires its single frozen circularity record")
    exclusions = (circularity_record or {}).get("exclusions", {})
    instruments, identities = [], []
    for row in inventory["candidates"]:
        if row["list_role"] != "main_candidate":
            continue
        key = row["candidate_id"]
        source = metadata.get(key, {})
        check = checks.get(key, {})
        start = max(row["share_class_inception"], source.get("first_observed", row["share_class_inception"]))
        if check.get("verified_listing_start"):
            start = max(start, check["verified_listing_start"])
        if key == "ETF02":
            start = max(start, "2014-07-02")
        if key == "ETF15":
            start = max(start, "2024-01-08")
        currency = source.get("currency", "UNKNOWN")
        instrument = Instrument(
            instrument_id=key, name=row["name"], asset_class=row["asset_class"],
            sub_asset_class=row["sub_asset_class"], return_kind="fund_total_return",
            price_series_id=source.get("price_series_id", "UCITS_" + key + ".adj_close"),
            currency=currency, calendar="XETR" if row["exchange"] == "Xetra" else "XLON",
            inception=row["share_class_inception"], listing_start=start,
            owner_decision=row["owner_decision"], eligibility=row["uk_underlying_eligibility"],
            isin=row["isin"], provider="yahoo", quote_scale=source.get("quote_scale", 1),
            timezone=source.get("meta", {}).get("exchangeTimezoneName", "Europe/London"),
            mapping_rule="native_hold", mapping_approval_id="research-measurement-M1-2026-11-25",
            close_time_source="exchange_calendars-" + importlib.metadata.version("exchange_calendars"),
            circularity=("direct" if key == "ETF01" else "proxy_direct" if key in DIRECT else "indirect"),
            excluded_inputs=DIRECT.get(key, ()),
            identity_evidence=row["issuer_source"], methodology_evidence="docs/PERFORMANCE_MEASUREMENT_RECORD.md",
            return_definition="Actual Yahoo chart adjclose: split/dividend-adjusted trading-line level; "
                              "distributions embedded, never added twice. Provider-restated/non-PIT.",
            display_label=labels[key], display_label_evidence="docs/DISPLAY_LABELS.md",
            ticker=row["search_ticker"], trading_line=row["exchange"],
            return_basis="own_currency" if own_currency and currency != "USD" else "usd",
            cash_currency=currency if own_currency else "USD",
            cash_series_ids=(("GBP.CASH.SONIA",) if currency == "GBP" else
                             ("EUR.CASH.EONIA", "EUR.CASH.ESTR") if currency == "EUR" else ())
                            if own_currency else (),
            cash_day_count=360 if own_currency and currency == "EUR" else 365,
        )
        if own_currency:
            circular = exclusions.get(key, {})
            instrument = replace(instrument, circularity=circular.get("classification", "indirect"),
                                 excluded_inputs=tuple(circular.get("sources", ())),
                                 methodology_evidence="docs/PERFORMANCE_CONVENTION_V1.md + PERFORMANCE_MEASUREMENT_RECORD.md M1")
        instrument.validate()
        instruments.append(instrument)
        identities.append({
            **asdict(instrument), "source_verified": identity_verified(check),
            "identity_limits": check.get("caveats", check.get("caveat", "Exact source identity review unavailable")),
            "verified_listing_start": check.get("verified_listing_start"),
            "circularity_approval": ("owner-directed convention-v1.3; never used for primary filtering"
                                     if own_currency else "research recommendation only; not owner-approved; never used for primary ranking"),
            "source_first_observed": source.get("first_observed"), "source_last_observed": source.get("last_observed"),
            "research_scope": "owner-authorised proposed research; investment/eToro approval NOT granted",
            "unavailable_reason": ("Issuer ISIN/trading-line identity unverified; withheld from empirical comparisons"
                                   if own_currency and not identity_verified(check) else
                                   "" if own_currency or currency == "USD" else
                                   "FX convention/tolerance unapproved; no USD returns substituted"),
        })
    if len(instruments) != 38:
        raise ValueError("This owner request authorises exactly the current 38 main candidates")
    return tuple(instruments), pd.DataFrame(identities)


def run_actual(inventory_path, acquisition, out, *, cutoff=None):
    verify_run(DIAGNOSTIC)
    for name in ("spec.py", "data.py", "marketregime.py", "run.py"):
        if sha256(PACKAGE / name) != sha256(DIAGNOSTIC / "code/research/market_regime" / name):
            raise ValueError("Accepted detector changed")
    cutoff = pd.Timestamp(cutoff) if cutoff else pd.Timestamp.now(tz="UTC")
    if cutoff.tzinfo is None:
        raise ValueError("Explicit UTC/timezone cutoff required")
    cutoff = cutoff.tz_convert("UTC")
    directory = Path(out) / (cutoff.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    directory.mkdir(parents=True, exist_ok=False)
    _write(directory / "started.json", _json_bytes({"as_of": cutoff.isoformat(), "synthetic": False}))
    for name, path in {
        "inventory.json": Path(inventory_path), "source_metadata.json": Path(acquisition) / "source_metadata.json",
        "ingestion_outcomes.json": Path(acquisition) / "ingestion_outcomes.json",
        "corporate_actions_audit.json": Path(acquisition) / "corporate_actions_audit.json",
        "identity_review.json": ROOT / "docs/ACTUAL_SOURCE_IDENTITY_REVIEW.json",
        "ranking_config.json": ROOT / "docs/PERFORMANCE_RANKING_CONFIG.json",
        "measurement_record.md": ROOT / "docs/PERFORMANCE_MEASUREMENT_RECORD.md",
        "circularity_record.json": ROOT / "docs/PERFORMANCE_CIRCULARITY_RECORD.json",
        "display_labels.md": ROOT / "docs/DISPLAY_LABELS.md",
        "m5_acceptance.md": ROOT / "docs/LABEL_REVIEW.md",
        "final_brief.md": ROOT / "docs/FINAL_REPORT_BRIEF.md",
    }.items():
        _write(directory / name, path.read_bytes())
    code = directory / "code"
    code.mkdir()
    for path in sorted(PACKAGE.glob("*.py")):
        _write(code / path.name, path.read_bytes())
    for path in (ROOT / "tests").glob("test_market*.py"):
        _write(code / "tests" / path.name, path.read_bytes())
    for path in Path(acquisition).glob("reports/*"):
        if path.is_file():
            _write(directory / "central_reports" / path.name, path.read_bytes())
    for path in (ROOT / "config/catalog.yaml", ROOT / "config/reference.yaml", ROOT / "config/providers.yaml"):
        _write(directory / "central_configuration" / path.name, path.read_bytes())
    instruments, identities = research_instruments(
        json.loads((directory / "inventory.json").read_text()),
        json.loads((directory / "source_metadata.json").read_text()),
        json.loads((directory / "identity_review.json").read_text()),
        display_labels=directory / "display_labels.md")
    identities.to_csv(directory / "identities.csv", index=False)
    _write(directory / "research_universe.json", _json_bytes({
        "status": "owner_authorised_proposed_research_NOT_investment_approval", "synthetic": False,
        "scope_authorization": "Use the current 38 main ETF candidates as the proposed research scope; keep SSAC optional.",
        "instruments": [asdict(i) for i in instruments],
    }))
    _write(directory / "performance_spec.json", _json_bytes(PerformanceSpec().configuration()))
    pd.DataFrame({
        "exposure": ["Broad commodity futures", "Gold futures", "Silver futures", "Industrial-metal futures",
                     "Energy futures", "Grain futures", "Soft-commodity futures", "Livestock futures",
                     "US dollar vs broad basket", "Euro vs US dollar", "Yen vs US dollar"],
        "status": "unavailable_for_funded_comparison",
        "reason": "Exact index/return convention unselected; no simulated or proxy history. Existing FX spot data is not funded TR.",
    }).to_csv(directory / "unavailable_indices.csv", index=False)
    print("CURRENT_SNAPSHOT", cutoff.isoformat(), flush=True)
    current = save_live_snapshot(directory / "live_snapshot", cutoff)
    print("CURRENT_STATE", json.dumps(current), flush=True)
    labels = pd.read_parquet(DIAGNOSTIC / "labels.parquet")
    schedule = pd.read_parquet(DIAGNOSTIC / "xnys_schedule.parquet")
    age = pd.DatetimeIndex(pd.read_parquet(DIAGNOSTIC / "xnys_age_dates.parquet").date)
    schedule.attrs["age_calendar"] = age
    detector_versions = pd.read_parquet(DIAGNOSTIC / "inputs.parquet")
    live_versions = pd.read_parquet(directory / "live_snapshot/inputs.parquet")
    rf = risk_free_events(live_versions)
    benchmark = Instrument("SPY_BENCHMARK", "SPDR S&P 500 ETF Trust analytical benchmark",
                          "Analytical benchmark", "US equities", "fund_total_return", "SPY.adj_close",
                          "USD", "XNYS", "1993-01-22", "2000-01-03", provider="yahoo",
                          role="benchmark", mapping_rule="xnys_clock", circularity="none",
                          close_time_source="exchange_calendars", timezone="America/New_York")
    print("READING_CENTRAL_ACTUAL_PRICES", flush=True)
    prices, fx, provenance = load_central_inputs(instruments, benchmark, end=str(cutoff.date()), as_of=cutoff)
    inputs = directory / "inputs"
    inputs.mkdir()
    for key, frame in prices.items():
        _parquet(inputs / (key + "_prices.parquet"), frame)
    for key, frame in fx.items():
        _parquet(inputs / (key + "_fx.parquet"), frame)
    for key, frame in provenance.items():
        _parquet(inputs / (key + "_central_provenance.parquet"), frame)
    _parquet(inputs / "accepted_labels.parquet", labels, index=True)
    _parquet(inputs / "accepted_schedule.parquet", schedule, index=True)
    _parquet(inputs / "accepted_detector_versions.parquet", detector_versions)
    _parquet(inputs / "age_calendar.parquet", pd.DataFrame({"date": age}))
    _parquet(inputs / "risk_free.parquet", rf)
    _write(inputs / "benchmark_identity.json", _json_bytes(asdict(benchmark)))
    cache = {}
    exclusion_records = []
    def relabel(excluded):
        key = tuple(sorted(excluded))
        if key not in cache:
            cache[key] = detect(detector_versions, schedule, DetectorSpec(), exclude=key)["labels"]
            filename = "ex_own_labels_%02d.parquet" % len(cache)
            _parquet(inputs / filename, cache[key], index=True)
            exclusion_records.append({"excluded_inputs": key, "labels_file": filename})
            (inputs / "exclusions.json").write_bytes(_json_bytes(exclusion_records))
        return cache[key]
    results = {}
    for lag in (0, 1):
        print("ACTUAL_ANALYSIS_EXTRA_EXECUTION_SESSIONS", lag, flush=True)
        tables = analyze(instruments, prices, fx, labels, schedule, rf, age, benchmark,
                         prices[benchmark.instrument_id], relabel=relabel,
                         spec=replace(PerformanceSpec(), extra_execution_sessions=lag))
        for name, table in tables.items():
            table.to_csv(directory / (name + ("_lag1" if lag else "") + ".csv"), index=False)
        results[lag] = tables
    tables = results[0]
    if current["status"] == "ASOF_ASSESSMENT":
        top, bottom, ranked = rank_candidates(tables["metrics"], identities, current["regime"])
    else:
        top = bottom = ranked = identities.iloc[:0].copy()
    ranked.to_csv(directory / "rankings.csv", index=False)
    top.to_csv(directory / "top_candidates.csv", index=False)
    bottom.to_csv(directory / "bottom_candidates.csv", index=False)
    if current["status"] == "ASOF_ASSESSMENT":
        for sample, overlay in (("common_window", "all"), ("own_life", "stressed" if current["stressed"] else "calm")):
            _, _, sensitivity = rank_candidates(tables["metrics"], identities, current["regime"],
                                                sample=sample, overlay=overlay)
            sensitivity.to_csv(directory / ("ranking_" + sample + "_" + overlay + ".csv"), index=False)
    write_one_page(directory / "report.pdf", labels, tables["metrics"], identities, current, top, bottom)
    print("ONE_PAGE_PDF", directory / "report.pdf", flush=True)
    _write(directory / "pending_visual_review.json", _json_bytes({
        "status": "ACTUAL_REPORT_WRITTEN_NOT_YET_VISUALLY_SEALED", "synthetic": False,
        "live_status": current["status"], "usd_lines": int(identities.currency.eq("USD").sum()),
        "non_usd_fx_unavailable": int(identities.currency.ne("USD").sum()), "ranked": len(ranked),
    }))
    return directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", default=str(ROOT / "docs/ETF_CANDIDATE_INVENTORY.json"))
    parser.add_argument("--acquisition", required=True)
    parser.add_argument("--out", default=str(PACKAGE / "actual_runs"))
    parser.add_argument("--cutoff")
    args = parser.parse_args()
    print(run_actual(args.inventory, args.acquisition, args.out, cutoff=args.cutoff))
