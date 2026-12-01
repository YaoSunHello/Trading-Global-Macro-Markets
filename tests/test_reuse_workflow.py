import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from conftest import route_fred
from macrodb import cli, db
from macrodb.research import assess_gaps, data_catalog
from macrodb.silver import SilverBuilder
from research_library import resolve_component, search_components

ROOT = Path(__file__).resolve().parents[1]
SERIES = "US.CPI.ALL_ITEMS.SA"


@pytest.fixture
def inventory(synced, settings, registry, ingester, http):
    route_fred(http, {"CPIAUCSL": [
        ("2024-01-01", "300", "2024-02-13"),
        ("2024-02-01", "301", "2024-03-12"),
    ]})
    ingester.run(series_ids=[SERIES], providers=["fred"])
    SilverBuilder(synced).build()
    return data_catalog(synced, settings, registry)


def requirement(**changes):
    return {"series_id": SERIES, "provider": "fred", "field": "value",
            "start": "2024-01-01", "end": "2024-02-01",
            "require_pit": True, **changes}


def assessment(inventory, **changes):
    return assess_gaps(inventory, {"study_id": "test", "data": [requirement(**changes)]})["items"][0]


def test_catalog_retains_empty_datasets_storage_provenance_and_update_modes(inventory, settings):
    configured = yaml.safe_load((ROOT / "config/catalog.yaml").read_text())
    assert set(inventory.dataset_id) == {item["dataset_id"] for item in configured["datasets"]}
    row = inventory[inventory.series_id.eq(SERIES)].iloc[0]
    assert row.n_obs == 2 and row.first_date.isoformat() == "2024-01-01"
    assert row.update_mode == "overlap" and "silver_observation" in row.storage_location
    assert row.current_transformation_sha256 == hashlib.sha256(
        (ROOT / "src/macrodb/silver.py").read_bytes()
    ).hexdigest()
    assert inventory[inventory.provider_id.eq("etoro")].update_mode.eq("full").all()
    event = inventory[inventory.provider_id.eq("fomc")].iloc[0]
    assert event.n_obs == 0 and "bronze_policy_event" in event.storage_location
    assert "target_low" in event.field_id and event.update_mode == "policy_document_incremental"
    assert "SECRET-KEY-123" not in inventory.to_csv(index=False)


@pytest.mark.parametrize(("changes", "issues"), [
    ({}, []),
    ({"start": "2023-12-01", "end": "2024-03-01"}, ["needs_history", "needs_update"]),
    ({"end": "2024-02-02", "end_tolerance_days": 1}, []),
    ({"series_id": "UNKNOWN"}, ["unregistered_mapping"]),
    ({"provider": "yahoo"}, ["unregistered_mapping"]),
    ({"field": "close"}, ["unregistered_mapping"]),
    ({"series_id": "SPY.adj_close", "provider": "yahoo", "field": "adj_close"}, ["missing_data"]),
])
def test_gap_screen_checks_exact_sources_dates_and_missing_data(inventory, changes, issues):
    result = assessment(inventory, **changes)
    assert result["issues"] == issues
    assert result["status"] == ("needs_attention" if issues else "reuse_candidate")


def test_gap_screen_refuses_to_hide_quality_or_unreliable_availability(inventory):
    mask = inventory.series_id.eq(SERIES)
    inventory.loc[mask, ["n_gaps", "n_suspect"]] = 1
    inventory.loc[mask, "pit_reliable"] = False
    assert assessment(inventory)["issues"] == [
        "quality_or_gap_review", "historical_availability_review"
    ]
    assert assessment(inventory, require_pit=False)["issues"] == ["quality_or_gap_review"]
    duplicate = pd.concat([inventory, inventory[mask]], ignore_index=True)
    assert assessment(duplicate)["issues"] == ["ambiguous_source_mapping"]


@pytest.mark.parametrize("changes", [
    {"start": "2024-03-01"}, {"end": "NaT"}, {"require_pit": "false"},
    {"end_tolerance_days": -1}, {"end_tolerance_days": 0.5},
    {"start": "2024-01-01T12:00:00"}, {"end": "2024-02-01T00:00:00Z"},
])
def test_gap_screen_rejects_misleading_requirements(inventory, changes):
    with pytest.raises(ValueError):
        assessment(inventory, **changes)


def test_inventory_cli_is_read_only_closed_and_never_fetches(synced, settings, registry, http,
                                                           tmp_path, monkeypatch, capsys):
    synced.close()
    before = hashlib.sha256(settings.db_path.read_bytes()).hexdigest()
    original_connect, modes = db.connect, []

    def connect(st, read_only=False):
        modes.append(read_only)
        return original_connect(st, read_only=read_only)

    monkeypatch.setattr(cli.db, "connect", connect)
    monkeypatch.setattr(cli.ProviderRegistry, "from_yaml", lambda *args: registry)
    out = tmp_path / "catalog.csv"
    args = ["--home", str(settings.home), "--config", str(settings.config_dir)]
    assert cli.main([*args, "catalog-report", "--out", str(out)]) == 0
    requirements = tmp_path / "requirements.yaml"
    requirements.write_text(yaml.safe_dump({"study_id": "empty", "data": [requirement()]}))
    result = tmp_path / "assessment.json"
    assert cli.main([*args, "assess-data", str(requirements), "--out", str(result)]) == 2
    assert json.loads(result.read_text())["items"][0]["issues"] == ["missing_data"]
    assert modes == [True, True] and not http.calls
    assert hashlib.sha256(settings.db_path.read_bytes()).hexdigest() == before
    writable = original_connect(settings)
    writable.close()  # A leaked read-only connection would reject a different connection configuration.


def test_component_resolution_uses_existing_numerics_and_records_effective_identity():
    from research.targets import par_bond_return

    component = resolve_component("treasury_par_bond_return", "1.0.0", {"n_years": 10.0})
    inputs = {"y0": np.array([0.04, 0.03]), "y1": np.array([0.05, 0.03]),
              "tau": np.array([1 / 12, 0.5])}
    np.testing.assert_array_equal(component(**inputs), par_bond_return(**inputs, n_years=10.0))
    identity = component.provenance()
    assert identity["parameters"] == {"n_years": 10.0}
    assert identity["implementation_sha256"] == hashlib.sha256(
        (ROOT / "research/targets.py").read_bytes()
    ).hexdigest()
    assert identity["dependencies"]["numpy"] == np.__version__
    with pytest.raises(ValueError, match="configured parameters"):
        component(**inputs, n_years=8)


@pytest.mark.parametrize(("version", "parameters", "error"), [
    ("2.0.0", {}, KeyError), ("1.0.0", {"lookback": 2}, ValueError),
    ("1.0.0", [], ValueError), ("1.0.0", {"n_years": float("nan")}, ValueError),
])
def test_component_resolution_rejects_unknown_versions_and_unrecordable_parameters(version, parameters, error):
    with pytest.raises(error):
        resolve_component("treasury_par_bond_return", version, parameters)


def test_registry_examples_resolve_and_definition_files_are_hashed():
    for entry in search_components():
        component = resolve_component(entry["name"], entry["version"])
        identity = component.provenance()
        for path, digest in identity["definition_files"].items():
            assert digest == hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        for path in entry["validation"]["evidence"]:
            assert (ROOT / path).exists()
    assert search_components("Treasury")
    assert not search_components("MACD")
    assert not search_components("PCA")
    altered = search_components("treasury_par_bond_return")[0]
    altered["parameters"]["n_years"] = 99
    assert resolve_component("treasury_par_bond_return", "1.0.0").parameters["n_years"] == 8.0
