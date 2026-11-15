from __future__ import annotations

import csv
import io

from ..http import ProviderError
from ..timeutil import parse_obs_date
from .base import FetchedPage, FetchResult, ProviderAdapter, RawObs, to_float


class OecdAdapter(ProviderAdapter):
    """One explicitly selected SDMX series per catalog mapping; never merges dimensions."""

    provider_id = 'oecd'
    incremental = 'full'  # Revised historical macro data, no archived vintages.

    def fetch(self, req, since=None, until=None):
        url = self.config['base_url'].rstrip('/') + '/' + req.source_series_id
        params = {'format': 'csvfile', 'dimensionAtObservation': 'AllDimensions'}
        if since:
            params['startPeriod'] = since.isoformat()
        if until:
            params['endPeriod'] = until.isoformat()
        r = self.http.get(url, params=params, headers={'Accept': 'text/csv'})
        if r.status != 200:
            raise ProviderError(f'OECD HTTP {r.status}')
        return FetchResult([FetchedPage(url, params, r.status, r.content, r.content_type,
                                       self.parse(r.content, req))],
                           ['No historical vintages; availability is ingestion time only.'])

    @staticmethod
    def parse(content, req):
        rows = csv.DictReader(io.StringIO(content.decode('utf-8-sig')))
        if not rows.fieldnames or not {'TIME_PERIOD', 'OBS_VALUE'} <= set(rows.fieldnames):
            raise ProviderError('OECD response missing TIME_PERIOD/OBS_VALUE')
        obs, identities = [], set()
        for row in rows:
            for key, expected in req.params.get('dimensions', {}).items():
                if row.get(key) != str(expected):
                    raise ProviderError(f'Unexpected OECD {key}: {row.get(key)!r}')
            # All non-observation dimensions identify the source series.
            identities.add(tuple((k, v) for k, v in row.items()
                                 if k not in ('TIME_PERIOD', 'OBS_VALUE') and not k.startswith('OBS_')
                                 and k not in ('DECIMALS', 'LAST_UPDATED', 'ACTION')))
            raw = row['TIME_PERIOD']
            d = parse_obs_date(raw)
            if d is None:
                raise ProviderError(f'Invalid OECD period: {raw}')
            obs.append(RawObs(req.fields[0], raw, d, row['OBS_VALUE'], to_float(row['OBS_VALUE']),
                              source_attrs={k: v for k, v in row.items() if k not in ('TIME_PERIOD', 'OBS_VALUE')}))
        if len(identities) > 1:
            raise ProviderError('OECD selection returned multiple series or changing dimensions')
        if not obs:
            raise ProviderError('OECD response contains no observations')
        return obs
