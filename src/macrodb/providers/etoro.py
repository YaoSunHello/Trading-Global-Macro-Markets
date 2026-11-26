from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from collections import Counter
import json
import os
import uuid

from ..http import ProviderError
from .base import FetchedPage, FetchResult, ProviderAdapter, RawObs, SeriesRequest, to_float

BASE = "https://public-api.etoro.com/api/v1/market-data"


class EtoroAdapter(ProviderAdapter):
    """Archive each latest-1000 response; the central append-only writer merges history."""

    provider_id = "etoro"
    incremental = "full"

    def fetch(self, req: SeriesRequest, since: date | None = None, until: date | None = None) -> FetchResult:
        key = self.require_credential()
        user = os.environ.get(self.config.get("user_key_env_var", "ETORO_USER_KEY"))
        if not user:
            raise ProviderError("etoro: missing ETORO_USER_KEY")
        url = f"{BASE}/instruments/{int(req.source_series_id)}/history/candles/asc/OneDay/1000"
        response = self.http.get(url, headers={
            "x-api-key": key, "x-user-key": user, "x-request-id": str(uuid.uuid4())})
        if response.status != 200:
            raise ProviderError(f"eToro HTTP {response.status} for instrument {req.source_series_id}")
        cutoff = datetime.now(timezone.utc)
        rows = self.parse(response.content, req, fetched_at=cutoff, until=until)
        return FetchResult(pages=[FetchedPage(
            url, {"candles_count": 1000, "finality_cutoff": cutoff.isoformat()},
            response.status, response.content, response.content_type or "application/json", rows)])

    @staticmethod
    def parse(content: bytes, req: SeriesRequest, *, fetched_at: datetime,
              until: date | None = None) -> list[RawObs]:
        try:
            doc = json.loads(content)
            if doc["interval"] != "OneDay":
                raise ValueError("Not a daily candle response")
            groups = doc["candles"]
            rows, parsed = [], []
            for group in groups:
                if int(group["instrumentId"]) != int(req.source_series_id):
                    raise ValueError("Wrong instrument in candle response")
                for candle in group["candles"]:
                    if int(candle["instrumentID"]) != int(req.source_series_id):
                        raise ValueError("Wrong instrument in candle")
                    stamp = datetime.fromisoformat(candle["fromDate"].replace("Z", "+00:00"))
                    if stamp.tzinfo is None:
                        raise ValueError("Candle timestamp needs a timezone")
                    stamp = stamp.astimezone(timezone.utc)
                    parsed.append((stamp, candle))
            counts = Counter(stamp.date() for stamp, _ in parsed)
            for stamp, candle in parsed:
                day = stamp.date()
                if stamp + timedelta(days=1) > fetched_at or (until and day > until):
                    continue
                for field in req.fields:
                    raw = candle.get(field)
                    value = None if raw is None else str(raw)
                    rows.append(RawObs(
                        field_id=field, obs_date_raw=candle["fromDate"], observation_date=day,
                        observation_ts=stamp.replace(tzinfo=None), value_raw=value, value_num=to_float(value),
                        source_attrs={"original_snapshot_fetched_at": fetched_at.isoformat(),
                                      "finality_rule": "fromDate plus 24 hours before fetch",
                                      "basis": "unadjusted API price; roll treatment unverified",
                                      **({"snapshot_duplicate_date": True} if counts[day] > 1 else {})}))
            return rows
        except (ValueError, KeyError, TypeError) as error:
            raise ProviderError(f"eToro daily response invalid: {error}") from error
