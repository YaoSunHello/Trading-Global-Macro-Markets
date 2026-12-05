import copy

import pytest
import yaml

from research.etf_screening import universe


def test_shipped_dictionaries_are_consistent():
    table = universe.load_universe(check_inbox=False)
    assert (table["status"] == "collected").sum() == 51
    assert (table["status"] == "candidate").sum() == 12
    assert table["isin"].is_unique
    assert {"asset_class", "peer_group", "family", "funds_in_segment"} <= set(table.columns)


def _copy_config(tmp_path, mutate):
    for name in ("asset_classes.yaml", "segments.yaml", "etfs.yaml"):
        (tmp_path / name).write_text((universe.CONFIG / name).read_text(encoding="utf-8"), encoding="utf-8")
    data = yaml.safe_load((tmp_path / "etfs.yaml").read_text(encoding="utf-8"))
    mutate(data["etfs"])
    (tmp_path / "etfs.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    return tmp_path


def test_comparison_fund_in_existing_segment_is_accepted(tmp_path):
    def add(rows):
        extra = copy.deepcopy(rows[0]); extra.update(isin="IE00BTESTA11", ticker="NEWF", role="comparison")
        rows.append(extra)
    table = universe.load_universe(_copy_config(tmp_path, add), check_inbox=False)
    assert table.loc[table.ticker == "NEWF", "funds_in_segment"].iloc[0] == 2


@pytest.mark.parametrize("change,message", [
    (lambda r: r[0].update(segment_id="NOPE"), "unknown segment_id"),
    (lambda r: r[0].update(role="main"), "role must be"),
    (lambda r: r[0].update(isin="BAD"), "malformed ISIN"),
    (lambda r: r.append(dict(r[0])), "duplicate isin"),
    (lambda r: r.append({**r[0], "isin": "IE00BTESTA11", "ticker": "ZZZZ"}), "more than one primary"),
])
def test_bad_rows_are_rejected(tmp_path, change, message):
    with pytest.raises(ValueError, match=message):
        universe.load_universe(_copy_config(tmp_path, change), check_inbox=False)


def test_candidate_cannot_be_primary(tmp_path):
    def bad(rows):
        extra = copy.deepcopy(rows[0]); extra.update(isin="IE00BTESTA11", ticker="NEWF", role="primary", status="candidate")
        rows.append(extra)
    with pytest.raises(ValueError, match="candidate cannot be primary"):
        universe.load_universe(_copy_config(tmp_path, bad), check_inbox=False)


def test_candidate_needs_no_inbox_folder(tmp_path):
    def add(rows):
        extra = copy.deepcopy(rows[0]); extra.update(isin="IE00BTESTA11", ticker="NEWF", role="comparison", status="candidate")
        rows.append(extra)
    config = _copy_config(tmp_path, add)
    with pytest.raises(ValueError) as err:          # collected funds still need folders; the candidate must not be reported
        universe.load_universe(config, inbox=tmp_path / "no_inbox")
    assert "NEWF" not in str(err.value)
