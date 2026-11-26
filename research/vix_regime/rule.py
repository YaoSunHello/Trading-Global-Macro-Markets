"""Holdings-independent VIX/VIX3M conditions, using bounded snapshots only."""
from dataclasses import dataclass
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd

from signal_backtest.provenance import canonical, frame_hash
from signal_backtest.signals import SignalDefinition


@dataclass(frozen=True)
class VixRegimeRule:
    definition: SignalDefinition
    candidate: str
    # Actual exchange sessions, including the warm-up predecessor before the test.
    session_dates: tuple[str, ...]

    def __post_init__(self):
        if self.candidate == "SPY" or set(self.definition.asset_series) != {self.candidate, "SPY"}:
            raise ValueError("One candidate and SPY per independent rotation portfolio")
        if list(self.session_dates) != sorted(set(self.session_dates)) or len(self.session_dates) < 2:
            raise ValueError("Declare sorted, unique exchange session dates including warm-up")

    def configuration(self):
        return {"type": "vix_maturity_slope_regime_only", "definition": self.definition,
                "candidate": self.candidate, "fallback": "SPY",
                "score": "VIX3M / VIX - 1 (fraction)",
                "contango": "VIX < VIX3M -> SPY", "backwardation": "VIX > VIX3M -> candidate",
                "equality": "candidate", "invalid": "exit to cash via sizing policy",
                "timing": "previous completed exchange session; next-calendar-midnight reconstructed availability",
                "session_dates": self.session_dates, "eVRP": "not used; separate future hypothesis",
                "implementation_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}

    def evaluate(self, snapshot, asset_id):
        if asset_id not in self.definition.asset_series:
            raise ValueError("Unknown asset")
        frames = {sid: snapshot.history(sid, limit=1) for sid in ("VIX.close", "VIX3M.close")}
        reason = next((f"{sid}:{snapshot.invalid_reason(sid)}" for sid in frames
                       if snapshot.invalid_reason(sid)), "")
        date = snapshot.decision_ts.tz_convert("America/New_York").strftime("%Y-%m-%d")
        dates = np.array(self.session_dates)
        pos = dates.searchsorted(date, side="left") - 1
        expected = dates[pos] if pos >= 0 else None
        if not reason:
            for sid, f in frames.items():
                if f.empty or not f.usable.all() or not np.isfinite(f.value.iloc[-1]) or f.value.iloc[-1] <= 0:
                    reason = f"{sid}:missing_or_invalid_index"
                    break
                actual = f.observation_date.iloc[-1].tz_convert("America/New_York").strftime("%Y-%m-%d")
                if actual != expected:
                    reason = f"{sid}:missing_previous_session"
                    break
        history = pd.concat(list(frames.values()), ignore_index=True)
        values = dict(score=None, entry_long=None, exit_long=None, entry_short=None, exit_short=None)
        if not reason:
            vix, vix3m = (float(frames[s].value.iloc[-1]) for s in frames)
            selected = self.candidate if vix >= vix3m else "SPY"
            values.update(score=vix3m / vix - 1, entry_long=asset_id == selected, exit_long=asset_id != selected)
        warnings = []
        if not history.empty and history.reconstructed.any():
            warnings.append("reconstructed_availability")
        if not history.empty and (~history.pit_reliable | history.estimated).any():
            warnings.append("unverified_or_estimated_input")
        return {**values, "valid": not bool(reason), "invalid_reason": reason,
                "available_at": snapshot.decision_ts if history.empty else history.effective_available_at.max(),
                "input_lineage": canonical(history.bronze_id.tolist()), "input_hash": frame_hash(history),
                "availability_warnings": canonical(warnings)}
