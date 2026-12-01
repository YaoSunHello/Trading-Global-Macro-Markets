"""Synthetic fixtures only: no issuer files are committed."""
import numpy as np
import pandas as pd
import pytest

from macrodb.etf import ishares
from research_library.etf import tracking


def _sheet(name, rows):
    body = "".join("<ss:Row>" + "".join(f'<ss:Cell><ss:Data ss:Type="String">{v}</ss:Data></ss:Cell>' for v in row)
                   + "</ss:Row>" for row in rows)
    return f'<ss:Worksheet ss:Name="{name}"><ss:Table>{body}</ss:Table></ss:Worksheet>'


def test_fund_file_parses_sept_dates_facts_and_published(tmp_path):
    path = tmp_path / "x_fund.xls"
    path.write_text("﻿<ss:Workbook>" + "".join([
        _sheet("Key Facts", [["ISIN", "IE000TEST0001"], ["Total Expense Ratio", "0.07%"]]),
        _sheet("Historical NAVs", [["Historical NAVs"], ["02/Sept/2025", "1,001.5"], ["01/Sept/2025", "1,000.0"]]),
        _sheet("Growth of Hypothetical 10,000", [["", "Fund", "S&amp;P Index"],
               ["Tue, 02 Sept 2025", "10,015.00", "10,016.00"], ["Mon, 01 Sept 2025", "10,000.00", "10,000.00"]]),
        _sheet("Performance Returns", [["Annualised"], ["as of", "30/Sept/2025"], ["1y", "3y", "Incept."],
               ["Total Return (%)", "5.1", "-", "4.0"], ["Benchmark (%)", "5.0", "-", "3.9"]]),
    ]) + "</ss:Workbook>", encoding="utf-8")
    data = ishares.read_fund_file(path)
    assert data["nav"].iloc[-1] == 1001.5
    assert data["benchmark_name"] == "S&P Index"
    assert data["facts"]["ISIN"]["value"] == "IE000TEST0001"
    assert data["published"] == [{"as_of": pd.Timestamp("2025-09-30"), "years": 1, "fund_pct": 5.1, "benchmark_pct": 5.0}]


def test_holdings_drops_footer_and_reads_date(tmp_path):
    path = tmp_path / "T_holdings.csv"
    path.write_text('Fund Holdings as of,"27/Nov/2025"\n\nTicker,Name,Weight (%),Market Value\n'
                    '"A","Alpha","60.00","1,200"\n"B","Beta","40.00","800"\n"Disclaimer text"\n')
    as_of, frame = ishares.read_holdings(path)
    assert as_of == pd.Timestamp("2025-11-27")
    assert list(frame["Name"]) == ["Alpha", "Beta"] and frame["Weight (%)"].sum() == 100


def _frame(periods=1600, daily_drag=0.00001):
    dates = pd.bdate_range("2019-01-01", periods=periods)
    returns = np.random.default_rng(1).normal(0.0003, 0.01, periods)
    returns[0] = 0
    benchmark = pd.Series(100 * np.cumprod(1 + returns), index=dates)
    fund = pd.Series(100 * np.cumprod(1 + returns - daily_drag * (returns != 0)), index=dates)
    return fund, benchmark


def test_align_drops_dates_without_nav():
    fund, benchmark = _frame(10)
    nav = fund.drop(fund.index[3])
    assert fund.index[3] not in tracking.align(nav, fund, benchmark).index


def test_constant_drag_gives_negative_td_and_near_zero_te():
    fund, benchmark = _frame()
    result = tracking.tracking_statistics(tracking.align(fund, fund, benchmark))["windows"][1]
    assert result["status"] == "ok" and -35 < result["td_bp"] < -20
    assert result["te_daily_bp"] < 0.5 and result["n_monthly"] == 36


def test_spike_is_excluded_from_statistics_but_input_unchanged():
    fund, benchmark = _frame()
    clean = tracking.tracking_statistics(tracking.align(fund, fund, benchmark))["windows"][1]
    broken = benchmark.copy()
    broken.iloc[-100] *= 1.2
    frame = tracking.align(fund, fund, broken)
    before = frame.copy()
    stats = tracking.tracking_statistics(frame)
    assert len(stats["excluded"]) == 2
    assert stats["windows"][1]["td_bp"] == pytest.approx(clean["td_bp"], abs=1)
    assert stats["windows"][1]["te_daily_bp"] < 0.5
    pd.testing.assert_frame_equal(frame, before)


def test_level_rebase_excludes_one_day():
    fund, benchmark = _frame()
    benchmark = benchmark.copy()
    benchmark.iloc[-300:] *= 8.6
    stats = tracking.tracking_statistics(tracking.align(fund, fund, benchmark))
    assert len(stats["excluded"]) == 1
    assert -35 < stats["windows"][1]["td_bp"] < -20


def test_short_history_is_not_fabricated():
    fund, benchmark = _frame(400)
    windows = tracking.tracking_statistics(tracking.align(fund, fund, benchmark))["windows"]
    assert windows[0]["status"] == "ok"
    assert windows[1]["status"] == "insufficient_history" and windows[1]["td_bp"] is None


def test_reconciliation_matches_levels():
    fund, benchmark = _frame()
    frame = tracking.align(fund, fund, benchmark)
    as_of = frame.index[-1]
    start = frame.index[frame.index <= as_of - pd.DateOffset(years=1)][-1]
    growth = (frame.loc[as_of] / frame.loc[start] - 1) * 100
    published = [{"as_of": as_of, "years": 1, "fund_pct": growth["fund"], "benchmark_pct": growth["benchmark"]}]
    row = tracking.reconcile_annualised(frame, published)[0]
    assert abs(row["fund_diff_bp"]) < 1e-6 and abs(row["benchmark_diff_bp"]) < 1e-6
