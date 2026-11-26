from datetime import datetime, timezone
import hashlib
import json

import pytest

from macrodb.http import HttpResponse, ProviderError
from macrodb.ingest import Ingester
from macrodb.providers.base import SeriesRequest
from macrodb.providers.etoro import EtoroAdapter
from macrodb.silver import SilverBuilder
from research.market_regime.etoro_acquisition import cached_adapter, verified_snapshot


def payload(rows):
    return json.dumps({"interval": "OneDay", "candles": [{
        "instrumentId": 1, "candles": [{"instrumentID": 1, "fromDate": date, "open": value,
                                      "high": value, "low": value, "close": value, "volume": None}
                                     for date, value in rows]}]}).encode()


def snapshot(path, rows, fetched):
    path.mkdir()
    content = payload(rows)
    (path / "daily.json").write_bytes(content)
    record = {"file": "daily.json", "bytes": len(content), "http_status": 200, "instrument_id": 1,
              "sha256": hashlib.sha256(content).hexdigest(), "fetched_at_utc": fetched}
    (path / "manifest.json").write_text(json.dumps({"records": [record]}))
    return path


def test_original_open_day_never_imported_even_when_import_happens_later():
    content = payload([("2026-11-24T00:00:00Z", 1.), ("2026-11-25T00:00:00Z", 9.)])
    rows = EtoroAdapter.parse(content, SeriesRequest("etoro", "1", ["close", "volume"], "D"),
                              fetched_at=datetime(2026, 11, 25, 21, tzinfo=timezone.utc))
    assert len(rows) == 2
    assert rows[0].value_num == 1
    assert rows[1].value_num is None
    assert all(str(row.observation_date) == "2026-11-24" for row in rows)


def test_finality_boundary_and_ambiguous_duplicates():
    req = SeriesRequest("etoro", "1", ["close"], "D")
    cutoff = datetime(2026, 11, 25, tzinfo=timezone.utc)
    content = payload([("2026-11-24T00:00:00Z", 1.)])
    assert len(EtoroAdapter.parse(content, req, fetched_at=cutoff)) == 1
    duplicate = EtoroAdapter.parse(payload([("2026-11-24T00:00:00Z", 1.),
                                           ("2026-11-24T00:00:00Z", 2.)]), req, fetched_at=cutoff)
    assert [row.value_num for row in duplicate] == [1., 2.]
    assert all(row.source_attrs["snapshot_duplicate_date"] for row in duplicate)


def test_credentials_only_in_headers_not_archived_params_or_error(monkeypatch):
    monkeypatch.setenv("ETORO_API_KEY", "TEST-PRIVATE-API")
    monkeypatch.setenv("ETORO_USER_KEY", "TEST-PRIVATE-USER")
    class Http:
        def get(self, url, **kwargs):
            assert kwargs["headers"]["x-user-key"] == "TEST-PRIVATE-USER"
            return HttpResponse(url, 401, b"TEST-PRIVATE-API TEST-PRIVATE-USER")
    adapter = EtoroAdapter(Http(), {"auth_env_var": "ETORO_API_KEY"})
    with pytest.raises(ProviderError) as error:
        adapter.fetch(SeriesRequest("etoro", "1", ["close"], "D"))
    assert "TEST-PRIVATE" not in str(error.value)


def test_snapshot_hash_and_path_validation(tmp_path):
    root = snapshot(tmp_path / "snapshot", [("2020-01-02T00:00:00Z", 1.)], "2020-01-03T12:00:00Z")
    verified_snapshot(root)
    (root / "daily.json").write_bytes(b"changed")
    with pytest.raises(ValueError, match="integrity"):
        verified_snapshot(root)


def test_monthly_window_merges_without_truncation_or_losing_revisions(tmp_path, synced, settings, registry):
    first = snapshot(tmp_path / "one", [("2020-01-02T00:00:00Z", 1.), ("2020-01-03T00:00:00Z", 2.)],
                     "2020-01-04T12:00:00+00:00")
    second = snapshot(tmp_path / "two", [("2020-01-03T00:00:00Z", 2.1), ("2020-01-06T00:00:00Z", 3.)],
                      "2020-01-07T12:00:00+00:00")
    for source in (first, second, second):
        adapter, _ = cached_adapter(source)
        registry.register_instance("etoro", adapter)
        result = Ingester(synced, settings, registry).run(["ETORO_1.close"], ["etoro"], "full", True)
        assert result["errors"] == 0
    assert result["rows_new"] == 0
    assert synced.execute("select count(*) from bronze_observation where provider_id='etoro'").fetchone()[0] == 4
    SilverBuilder(synced).build(["ETORO_1.close"])
    rows = synced.execute("select observation_date,value from silver_observation where series_id='ETORO_1.close' "
                          "qualify row_number() over(partition by observation_date "
                          "order by ingested_at desc,bronze_id desc)=1 order by observation_date").fetchall()
    assert [value for _, value in rows] == [1., 2.1, 3.]
