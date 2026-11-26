"""Performance configuration, separate from the unchanged detector specification."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

from .spec import FEATURES

VERSION = "performance-0.3"
FUNDED = {"fund_total_return", "fund_distributions", "index_total_return", "fx_total_return"}
RETURN_KINDS = FUNDED | {"index_excess_return", "price_index", "fx_spot"}
GROUPS = {**{k: "funded_total_return" for k in FUNDED},
          "index_excess_return": "futures_excess_return",
          "price_index": "price_only", "fx_spot": "spot_fx_only"}
EXCLUSIONS = set(FEATURES) | {s for members in FEATURES.values() for s in members} | {"g_equity"}


@dataclass(frozen=True)
class PerformanceSpec:
    version: str = VERSION
    detector_version: str = "1.2"
    detector_semantics: str = "1.2-S1"
    annual_sessions: int = 252
    min_days: int = 250
    min_episodes: int = 3
    drawdown_min_sessions: int = 20
    bootstrap_draws: int = 2000
    bootstrap_mean_block: int = 21
    bootstrap_seed: int = 1729
    confidence: float = .90
    rf_max_stale: int = 5
    color_limit: float = 2.
    bubble_area_at_10pct: float = 350.
    extra_execution_sessions: int = 0
    methodology_version: str = "convention-v1.3+M1"

    def configuration(self):
        return {
            **asdict(self),
            "pairing": "latest XNYS execution close <= native interval start; next actual native close ends interval",
            "fx": "explicit USD/local direction and quote scale; no later quote; bounded tolerance at each endpoint",
            "rf": "bank-discount decimal d ->365d/(360-91d); simple calendar-day accrual, prior-close available quote",
            "own_currency": "No FX conversion. GBP SONIA ACT/365; EUR EONIA through 2021 then ESTR ACT/360. "
                            "Transition by accrual calendar date; crossing intervals use both phase quotes "
                            "strictly known at their start, with pre-2022 ESTR fixing available to start 2022. "
                            "Latest strictly-before-start quote; SONIA two London business days at noon for the "
                            "free public route, EUR next TARGET business-day noon; reconstructed/non-PIT clocks.",
            "funded": "total return minus risk-free once; never add embedded collateral again",
            "excess_index": "reported separately; use index change directly as excess, no additional rf subtraction",
            "spot_price": "descriptive level changes only; no funded Sharpe, Sortino or benchmark alpha",
            "benchmark": "SPY analytical benchmark, exact UTC interval endpoints; unavailable alpha if unmatched",
            "episodes": "persistent-label episode identities; missing observations cannot manufacture episodes",
            "drawdown": "raw measurement-currency return incl initial wealth=1; gaps break coverage; incomplete episodes excluded",
            "bootstrap": "stationary bootstrap of concatenated cell days; approximation, never a strategy CI",
            "common": "latest first native holding date and eligible label across ALL INCLUDED holdings, then min last label; gaps reported; investment approvals separate",
            "annualization": "252 native trading intervals/year, not 252 imputed XNYS observations",
            "minimum_cell_unit": "250 UNIQUE governing XNYS label sessions and 3 label episodes; report native count separately",
            "histories": "one explicitly identified trading line; never auto-splice proxy, NAV or other listing history",
        }


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    name: str
    asset_class: str
    sub_asset_class: str
    return_kind: str
    price_series_id: str
    currency: str
    calendar: str
    inception: str
    listing_start: str
    owner_decision: str = "pending"
    eligibility: str = "unverified"
    role: str = "holding"
    isin: str = ""
    provider: str = ""
    price_adjustment: str = "total_return"
    quote_scale: float = 1.
    distribution_series_id: str = ""
    distribution_scale: float = 1.
    fx_series_id: str = ""
    fx_direction: str = ""
    fx_max_age_seconds: int = 0
    fx_valuation_time: str = ""
    fx_timezone: str = ""
    fx_approval_id: str = ""
    valuation_time: str = ""
    timezone: str = ""
    mapping_rule: str = ""
    mapping_approval_id: str = ""
    close_time_source: str = ""
    circularity: str = ""
    excluded_inputs: tuple[str, ...] = ()
    identity_evidence: str = ""
    methodology_evidence: str = ""
    return_definition: str = ""
    collateral: str = "embedded"
    live_history_start: str = ""
    backfilled_history_note: str = ""
    display_label: str = ""
    display_label_evidence: str = ""
    ticker: str = ""
    trading_line: str = ""
    return_basis: str = "usd"
    cash_currency: str = "USD"
    cash_series_ids: tuple[str, ...] = ()
    cash_day_count: int = 365

    @property
    def comparison_group(self):
        return GROUPS[self.return_kind]

    @property
    def risk_adjusted(self):
        return self.return_kind in FUNDED | {"index_excess_return"}

    def validate(self, *, empirical=False, as_of=None):
        import pandas as pd
        if not self.instrument_id or not self.name or not self.price_series_id:
            raise ValueError("Instrument identity and explicit central series are required")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", self.instrument_id):
            raise ValueError("Instrument identity must be a filesystem-safe identifier")
        for value in (self.inception, self.listing_start, *([self.live_history_start] if self.live_history_start else [])):
            if not isinstance(value, str) or pd.isna(pd.to_datetime(value, format="%Y-%m-%d", errors="coerce")):
                raise ValueError("Explicit ISO inception/listing/history dates required")
        if self.return_kind not in RETURN_KINDS:
            raise ValueError(f"{self.instrument_id}: explicit supported return_kind required")
        if self.quote_scale <= 0 or self.distribution_scale <= 0:
            raise ValueError("Quote/distribution scales must be positive")
        if self.return_basis not in {"usd", "own_currency"}:
            raise ValueError("Explicit USD or own-currency return basis required")
        if self.return_basis == "own_currency" and self.return_kind in FUNDED:
            if self.cash_currency != self.currency or not self.cash_series_ids:
                raise ValueError("Own-currency funded returns need that currency's explicit cash series")
            if self.cash_day_count not in {360, 365}:
                raise ValueError("Explicit overnight cash day count required")
            if self.fx_series_id:
                raise ValueError("Own-currency returns must not use FX conversion")
        if empirical and self.return_basis == "usd" and self.currency != "USD" and (not self.fx_series_id or self.fx_direction not in (
                "usd_per_local", "local_per_usd")):
            raise ValueError(f"{self.instrument_id}: non-USD input needs explicit FX identity/direction")
        if self.fx_max_age_seconds < 0:
            raise ValueError("Negative FX tolerance")
        if self.mapping_rule not in {"xnys_clock", "native_hold"}:
            raise ValueError("Explicit xnys_clock/native_hold mapping required")
        if self.mapping_rule == "xnys_clock" and self.calendar != "XNYS":
            raise ValueError("Non-XNYS lines cannot claim the XNYS closing clock")
        if self.return_kind == "fund_distributions":
            if self.price_adjustment != "split_only" or not self.distribution_series_id:
                raise ValueError("Cash distributions require split-only prices and explicit ex-date cashflows")
            if self.price_series_id.endswith(".adj_close"):
                raise ValueError("Do not add cash distributions to already adjusted prices")
        elif self.return_kind in FUNDED and self.price_adjustment != "total_return":
            raise ValueError("Funded returns require distribution-adjusted total-return levels")
        if self.return_kind == "index_excess_return" and self.collateral != "not_included":
            raise ValueError("Excess-return index must declare collateral not_included")
        if self.return_kind in {"price_index", "fx_spot"} and self.collateral != "none":
            raise ValueError("Spot/price-only series cannot claim funded collateral")
        if self.return_kind in FUNDED and self.collateral != "embedded":
            raise ValueError("Funded total return must already include its cash/collateral convention")
        if self.circularity not in {"none", "indirect", "direct", "proxy_direct"}:
            raise ValueError("Unknown circularity classification")
        if (self.circularity in {"direct", "proxy_direct"}) != bool(self.excluded_inputs):
            raise ValueError("Only direct exposures require an explicit nonempty exclusion list")
        if set(self.excluded_inputs) - EXCLUSIONS:
            raise ValueError("Unknown detector exclusion")
        if self.role not in {"holding", "benchmark"}:
            raise ValueError("Unknown instrument role")
        if pd.Timestamp(self.listing_start) < pd.Timestamp(self.inception):
            if self.return_kind.startswith("fund_"):
                raise ValueError("A trading line cannot predate fund inception")
            if not self.backfilled_history_note:
                raise ValueError("Pre-launch index backhistory requires explicit backfill disclosure")
        if empirical:
            if self.role == "holding" and self.owner_decision != "approved":
                raise ValueError(f"{self.instrument_id}: owner approval pending")
            if self.role == "holding" and (not self.display_label or not self.display_label_evidence):
                raise ValueError("Researcher exposure-label mapping is required for empirical rows")
            if self.role == "holding" and self.return_kind.startswith("fund_") and (
                    not self.isin or not self.ticker or not self.trading_line):
                raise ValueError("Fund ticker, ISIN and trading line are required in the identity table")
            if self.return_kind.startswith("fund_") and self.role == "holding":
                if self.eligibility != "verified_underlying":
                    raise ValueError(f"{self.instrument_id}: underlying eligibility is unverified")
                if not as_of or pd.Timestamp(self.inception) + pd.DateOffset(years=5) >= pd.Timestamp(as_of):
                    raise ValueError("ETF must have more than five years of actual live fund history")
            if not self.identity_evidence or not self.methodology_evidence or not self.return_definition:
                raise ValueError("Identity and return-methodology evidence are required")
            if self.return_basis == "usd" and self.currency != "USD" and (not self.fx_valuation_time or not self.fx_timezone):
                raise ValueError("FX fixing timezone/time must be explicit, not inferred")
            if self.return_basis == "usd" and self.currency != "USD" and (not self.fx_approval_id or not self.timezone):
                raise ValueError("FX timing tolerance/fixing approval and native timezone are pending")
            if self.mapping_rule == "native_hold" and not self.mapping_approval_id:
                raise ValueError("Native-hold empirical mapping approval is pending")
            if not self.close_time_source:
                raise ValueError("Versioned native close time source required")
            if not self.return_kind.startswith("fund_") and (
                    not self.valuation_time or not self.timezone or not self.live_history_start):
                raise ValueError("Index valuation clock and live/backfilled history must be specified")


def load_universe(path, *, empirical=True):
    doc = json.loads(Path(path).read_text())
    if doc.get("reporting_currency", "USD") != "USD":
        raise ValueError("Performance reporting currency must be USD")
    if not doc.get("instruments"):
        raise ValueError("Empty approved universe; candidates are not approved instruments")
    if empirical and doc.get("status") != "approved":
        raise ValueError("Universe is not explicitly owner-approved")
    instruments = tuple(Instrument(**{**row, "excluded_inputs": tuple(row.get("excluded_inputs", ())),
                                    "cash_series_ids": tuple(row.get("cash_series_ids", ()))})
                        for row in doc["instruments"])
    if len({i.instrument_id for i in instruments}) != len(instruments):
        raise ValueError("Duplicate instrument identities")
    for instrument in instruments:
        instrument.validate(empirical=empirical, as_of=doc.get("as_of"))
        if instrument.role != "holding":
            raise ValueError("Analytical benchmark belongs outside the holdings universe")
    benchmark = Instrument(**doc["benchmark"])
    benchmark.validate(empirical=empirical, as_of=doc.get("as_of"))
    if benchmark.instrument_id in {i.instrument_id for i in instruments}:
        raise ValueError("Analytical benchmark needs a separate instrument identity")
    if benchmark.role != "benchmark" or benchmark.currency != "USD" or benchmark.return_kind != "fund_total_return":
        raise ValueError("Explicit USD total-return analytical benchmark required")
    return doc, instruments, benchmark
