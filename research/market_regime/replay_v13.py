"""Verify all saved empirical metric cells without source access or report regeneration."""
import argparse
from dataclasses import fields, replace
import json
from pathlib import Path

import pandas as pd

from .analysis import analyze
from .performance_spec import Instrument, PerformanceSpec


def replay(directory):
    root = Path(directory)
    inputs = root / "inputs"
    universe = json.loads((root / "research_universe.json").read_text())
    def instrument(row):
        return Instrument(**{**row, "cash_series_ids": tuple(row.get("cash_series_ids", ())),
                             "excluded_inputs": tuple(row.get("excluded_inputs", ()))})
    instruments = tuple(instrument(row) for row in universe["instruments"]
                        if row["instrument_id"] in universe["included_ids"])
    benchmark = instrument(json.loads((inputs / "benchmark.json").read_text()))
    spec_record = json.loads((root / "performance_spec.json").read_text())
    spec = PerformanceSpec(**{f.name: spec_record[f.name] for f in fields(PerformanceSpec)})
    labels = pd.read_parquet(inputs / "historical_labels.parquet")
    schedule = pd.read_parquet(inputs / "schedule.parquet")
    age = pd.DatetimeIndex(pd.read_parquet(inputs / "age_calendar.parquet").date)
    schedule.attrs["age_calendar"] = age
    prices = {i.instrument_id: pd.read_parquet(inputs / f"{i.instrument_id}_prices.parquet")
              for i in (*instruments, benchmark)}
    cash = {"USD": pd.read_parquet(inputs / "risk_free.parquet")}
    for currency in ("GBP", "EUR"):
        cash[currency] = pd.read_parquet(inputs / f"cash_{currency}.parquet")
        cash[currency].attrs["age_calendar"] = pd.DatetimeIndex(
            pd.read_parquet(inputs / f"cash_calendar_{currency}.parquet").date)
    exclusions = {tuple(row["sources"]): pd.read_parquet(inputs / row["file"])
                  for row in json.loads((inputs / "exclusion_specs.json").read_text())}
    for lag in (0, 1):
        tables = analyze(instruments, prices, {}, labels, schedule, cash, age, benchmark,
                         prices[benchmark.instrument_id], relabel=lambda key: exclusions[tuple(sorted(key))],
                         spec=replace(spec, extra_execution_sessions=lag))
        old = pd.read_csv(root / ("metrics_lag1.csv" if lag else "metrics.csv"), float_precision="round_trip")
        if old.to_csv(index=False) != tables["metrics"].to_csv(index=False):
            raise AssertionError(f"Saved empirical metrics differ on replay, lag={lag}")
    return {"all_saved_metric_cells_exactly_reproduced_both_lags": True,
            "source_access": False, "report_regenerated": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory")
    args = parser.parse_args()
    print(json.dumps(replay(args.directory), indent=2))
