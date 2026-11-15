from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date, datetime

from ..http import ProviderError
from .base import FetchedPage, FetchResult, ProviderAdapter, RawObs, to_float


class FrenchAdapter(ProviderAdapter):
    """Monthly factor returns, in percent. Annual summary blocks are excluded."""

    provider_id = "french"
    incremental = "full"  # The library revises historical returns.

    def fetch(self, req, since=None, until=None):
        filename = req.params["file"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+_CSV.zip", filename):
            raise ProviderError("Invalid French archive filename")
        url = self.config["base_url"].rstrip("/") + "/" + filename
        r = self.http.get(url)
        if r.status != 200:
            raise ProviderError(f"French HTTP {r.status}")
        obs = self.parse(r.content, req)
        obs = [o for o in obs if (since is None or o.observation_date >= since)
               and (until is None or o.observation_date <= until)]
        return FetchResult([FetchedPage(url, {}, r.status, r.content, r.content_type, obs)],
                           ["Historical returns may be revised; availability is ingestion time only."])

    @staticmethod
    def parse(content, req):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                names = [n for n in z.namelist() if n.lower().endswith('.csv')]
                if len(names) != 1:
                    raise ProviderError("Expected exactly one CSV in French archive")
                text = z.read(names[0]).decode('utf-8-sig')
        except (zipfile.BadZipFile, UnicodeError) as e:
            raise ProviderError("Invalid French ZIP/CSV response") from e
        header = None
        obs = []
        column = req.params['column']
        for row in csv.reader(io.StringIO(text)):
            row = [v.strip() for v in row]
            if row and row[0] == '' and column in row:
                header = row
                continue
            if not row or not re.fullmatch(r'\d{6}', row[0]):
                continue
            if header is None or len(row) != len(header):
                raise ProviderError("French monthly row has no matching header")
            try:
                d = datetime.strptime(row[0], '%Y%m').date()
            except ValueError as e:
                raise ProviderError("Invalid French month") from e
            raw = row[header.index(column)]
            value = to_float(raw)
            if value in (-99.99, -999):
                value = None
            obs.append(RawObs(req.fields[0], row[0], d, raw, value,
                              source_attrs={'column': column, 'unit': 'percent'}))
        if not obs:
            raise ProviderError("French response contains no monthly observations")
        return obs
