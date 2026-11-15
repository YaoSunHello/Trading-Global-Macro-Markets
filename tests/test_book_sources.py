import io
import zipfile
from datetime import date

import pytest

from macrodb.http import ProviderError
from macrodb.providers.base import SeriesRequest
from macrodb.providers.french import FrenchAdapter
from macrodb.providers.oecd import OecdAdapter
from macrodb.silver import SilverBuilder


def archive(text):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('factors.csv', text)
    return b.getvalue()


def test_french_monthly_blocks_and_missing():
    req = SeriesRequest('french', 'factors', ['value'], 'M', {'column': 'HML'})
    data = archive('Notes\n,Mkt-RF,SMB,HML,RF\n192607,2.96,-2.56,-2.43,0.22\n'
                   '192608,2.64,-1.17,-99.99,0.25\n\nAnnual Factors\n, Mkt-RF,SMB,HML,RF\n1926,10,20,30,1\n')
    rows = FrenchAdapter.parse(data, req)
    assert len(rows) == 2
    assert rows[0].observation_date == date(1926, 7, 1)
    assert rows[0].value_num == -2.43
    assert rows[1].value_num is None and rows[1].value_raw == '-99.99'
    with pytest.raises(ProviderError):
        FrenchAdapter.parse(b'<html>blocked</html>', req)


def test_oecd_rejects_mixed_series_and_units():
    req = SeriesRequest('oecd', 'cli', ['value'], 'M', {'dimensions': {'UNIT_MULT': '0'}})
    head = 'REF_AREA,FREQ,UNIT_MULT,TIME_PERIOD,OBS_VALUE\n'
    rows = OecdAdapter.parse((head + 'USA,M,0,2020-01,100.2\n').encode(), req)
    assert rows[0].value_num == 100.2
    for body in ['USA,M,3,2020-01,100\n', 'USA,M,0,2020-01,100\nGBR,M,0,2020-01,101\n']:
        with pytest.raises(ProviderError):
            OecdAdapter.parse((head + body).encode(), req)
    with pytest.raises(ProviderError):
        OecdAdapter.parse(b'<html>blocked</html>', req)


def test_book_ingestion_provenance_and_idempotency(ingester, http, con):
    http.on('sdmx.oecd.org', lambda p: (200,
        b'REF_AREA,FREQ,MEASURE,UNIT_MEASURE,UNIT_MULT,ADJUSTMENT,TRANSFORMATION,METHODOLOGY,TIME_PERIOD,OBS_VALUE\n'
        b'USA,M,LI,IX,0,AA,IX,H,2020-01,100.2\n', 'text/csv'))
    http.on('ken.french', lambda p: (200, archive(',Mkt-RF,SMB,HML,RF\n202001,-0.11,-3.1,-6.2,0.13\n'), 'application/zip'))
    first = ingester.run(providers=['oecd', 'french'])
    assert first['errors'] == 0 and first['rows_new'] == 5
    assert ingester.run(providers=['oecd', 'french'])['rows_new'] == 0
    SilverBuilder(con).build()
    rows = con.execute("SELECT value, pit_reliable, availability_basis FROM silver_observation WHERE series_id='US.FF.HML.M'").fetchall()
    assert rows == [(-6.2, False, 'ingestion_only')]
    assert con.execute('SELECT count(*) FROM prov_raw_response').fetchone()[0] == 10
