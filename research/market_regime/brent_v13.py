"""v1.3 Brent treatment: pre-archive Brent is a reconstructed input like every other series.

v1.2 held Brent to genuine-vintage PIT, so its first usable date was the archive's first
release (2011-04-06 + 7-day floor).  v1.3 treats the *first-archive batch* rows for
observations too old to have been released inside the archive as reconstructed
(`pit_reliable=False`, availability = observation + 7 calendar days), exactly as the other
ingestion-only inputs.  Rows from later genuine vintages are untouched, so labels from the
first genuine Brent date onward remain comparable with v1.2.  No data is fetched.

Implemented as a wrapper so the hash-pinned v1.2 modules are not edited.
"""
from contextlib import contextmanager
from dataclasses import replace

import pandas as pd

from . import data as _data
from .spec import DetectorSpec

BRENT = "OIL.BRENT.SPOT"
FLOOR_DAYS = 7
V13 = DetectorSpec(version="1.3", semantics="1.3-S1")


def reconstruct_early_brent(source):
    """Mark first-archive-batch rows that predate the archive as reconstructed."""
    f = source.copy()
    rt = pd.to_datetime(f.realtime_start).dt.normalize()
    obs = pd.to_datetime(f.observation_date).dt.normalize()
    first_release = rt.min()
    early = rt.eq(first_release) & (obs + pd.Timedelta(days=FLOOR_DAYS)).lt(first_release)
    f.loc[early, "pit_reliable"] = False
    f.loc[early, "availability_basis"] = "reconstructed_brent_seven_days"
    return f, int(early.sum())


@contextmanager
def brent_reconstruction():
    original = _data.prepare_versions

    def patched(source, requirement, schedule, source_calendars):
        if requirement.series_id == BRENT:
            source, _ = reconstruct_early_brent(source)
        return original(source, requirement, schedule, source_calendars)

    _data.prepare_versions = patched
    try:
        yield
    finally:
        _data.prepare_versions = original
