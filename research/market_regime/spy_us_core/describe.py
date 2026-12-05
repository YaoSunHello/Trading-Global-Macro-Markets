"""Descriptive SPY addendum; reuses sealed inputs and existing calculations."""
from dataclasses import fields, replace, asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import pandas as pd
from research.market_regime.performance_spec import Instrument, PerformanceSpec
from research.market_regime.performance_data import prepare_panel, usd_levels
from research.market_regime.analysis import cell_metrics
from research.market_regime.spec import REGIMES
from signal_backtest.provenance import FrozenRun

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE = ROOT / 'research/market_regime/actual_runs/20261125T231059Z-6fbd7372'
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    # Pandas 3 defaults to Arrow strings; legacy cumulative labels need Python storage.
    pd.options.mode.string_storage = "python"
    seal=json.loads((BASE/'SEALED.json').read_text())
    assert sha(BASE/'manifest.json')==seal['manifest_sha256']
    manifest=json.loads((BASE/'manifest.json').read_text())
    inputs={}
    for rel, expected in manifest['artifacts'].items():
        if rel.startswith('inputs/') or rel=='performance_spec.json':
            assert sha(BASE/rel)==expected, rel
            inputs[str((BASE/rel).relative_to(ROOT))]=expected
    for p in [*HERE.glob('*.py'),HERE/'study_plan.yaml',HERE/'data_requirements.yaml',HERE/'gap_assessment.json',ROOT/'docs/ETF_CANDIDATE_INVENTORY.json',ROOT/'research/market_regime/analysis.py',ROOT/'research/market_regime/performance_data.py',ROOT/'research/market_regime/performance_spec.py']:
        inputs[str(p.relative_to(ROOT))]=sha(p)
    saved=json.loads((BASE/'performance_spec.json').read_text())
    spec=PerformanceSpec(**{f.name:saved[f.name] for f in fields(PerformanceSpec) if f.name in saved})
    bench=Instrument(**json.loads((BASE/'inputs/benchmark.json').read_text()))
    inst=replace(bench,instrument_id='ETF40',name='State Street SPDR S&P 500 ETF Trust',asset_class='Regional equity',sub_asset_class='US core equities',role='holding',listing_start='1993-01-29',circularity='direct',excluded_inputs=('SPX.close',),ticker='SPY',isin='US78462F1030',trading_line='NYSE Arca',display_label='US core equities')
    inst.validate()
    configuration={'study_id':'spy_us_core_regime_description','instrument':asdict(inst),'performance_spec':asdict(spec),'sensitivity':'saved SPX-excluded labels; IXIC remains','scope':'descriptive only; no portfolio or live approval'}
    run=FrozenRun.create(HERE/'experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),configuration,inputs)
    prices=pd.read_parquet(BASE/'inputs/SPY_BENCHMARK_prices.parquet')
    schedule=pd.read_parquet(BASE/'inputs/schedule.parquet')
    age=pd.DatetimeIndex(pd.read_parquet(BASE/'inputs/age_calendar.parquet')['date'])
    schedule.attrs['age_calendar']=age
    rf=pd.read_parquet(BASE/'inputs/risk_free.parquet')
    rows=[]
    for variant, filename in [('original','historical_labels.parquet'),('ex_spx','excluded_01.parquet')]:
        labels=pd.read_parquet(BASE/'inputs'/filename)
        panel=prepare_panel(prices,inst,labels,schedule,rf,age,usd_levels(prices,bench),spec=spec)
        panel.to_parquet(run.path/f'{variant}_intervals.parquet',index=False)
        for regime in REGIMES[1:]:
            f=panel[panel.regime.eq(regime)]
            metrics,dd=cell_metrics(f,episode_column='regime_episode',risk_adjusted=True,is_benchmark=True,spec=spec,key=f'ETF40:{variant}:{regime}')
            raw=f.loc[f.label_valid & f.raw_return.notna(),'raw_return']
            metrics.update(variant=variant,regime=regime,annualized_conditional_mean=raw.mean()*252,positive_day_fraction=raw.gt(0).mean())
            rows.append(metrics)
            dd.to_csv(run.path/f'{variant}_{regime}_episodes.csv',index=False)
    out=pd.DataFrame(rows); out.to_csv(run.path/'metrics.csv',index=False)
    prices.groupby('bar_status',dropna=False).size().to_csv(run.path/'source_bar_audit.csv')
    run.verify(configuration,inputs)
    lines=['# SPY — US core equities: historical regime performance','','Exploratory descriptive addendum, December 4, 2026. ETF40 is added to the research candidate list; archived reports and portfolio studies are unchanged.','','Saved Yahoo adjusted total-return prices and original rule-based labels are reused. Governing labels start April 2011; final return ends November 24, 2026. The unfinished November 25 bar is excluded. Labels known before the open govern the following close-to-close return.','','Annualized mean = 252 × average daily total return **within that regime**. It is not CAGR or the return of an executable switching strategy. Volatility and cash-excess Sharpe are also conditional. Drawdown is the worst complete contiguous regime episode lasting at least 20 trading days; it is not SPY’s full-period maximum drawdown.','','| Regime | Days | Episodes | Annualized mean | Volatility | Sharpe | Worst episode drawdown |','|---|---:|---:|---:|---:|---:|---:|']
    for r in out[out.variant.eq('original')].itertuples():
        lines.append(f'| {r.regime.replace("_"," ").title()} | {r.n_raw_days} | {r.n_episodes} | {r.annualized_conditional_mean:.1%} | {r.raw_annualized_volatility:.1%} | {r.sharpe:.2f} | {r.worst_episode_drawdown:.1%} |')
    lines+=['','## Economic interpretation','','- Goldilocks: strong returns with the lowest volatility and highest cash-excess Sharpe; the most favorable historical risk/return balance.','- Overheating: positive equity performance, but less reward per unit of risk than Goldilocks.','- Stagflation: approximately flat average returns with elevated volatility; the weakest historical environment.','- Early recession: the highest conditional average return, accompanied by the highest volatility and deepest episode drawdown. Rebounds and sharp selloffs can share this detector label; it is not a reliably defensive equity environment.','- Late recession: positive average returns, with a weaker risk/return balance than Goldilocks.','','## Circularity sensitivity','','SPX contributes directly to the detector, so the primary table can partly reflect how equity prices define the labels. Removing that input using the already saved alternative labels gives:','','| Regime | Days | Annualized mean | Sharpe |','|---|---:|---:|---:|']
    for r in out[out.variant.eq('ex_spx')].itertuples():
        lines.append(f'| {r.regime.replace("_"," ").title()} | {r.n_raw_days} | {r.annualized_conditional_mean:.1%} | {r.sharpe:.2f} |')
    lines+=['','Nasdaq remains a correlated equity input, so this sensitivity does not eliminate all circularity. These are the existing detector’s market regimes, not official business-cycle recession dates. Prices are restated source history and availability is reconstructed; this is not an independent point-in-time forecast test. No missing prices are invented. The inventory quality flags remain a review signal; saved interval validity, cash availability, sample sizes and episode diagnostics are retained in the artifacts.','','Full metrics include sample sufficiency and 90% stationary-bootstrap Sharpe intervals. Do not interpret differences between regimes as evidence of predictive trading profits.','','Artifact directory: '+str(run.path.relative_to(ROOT)), '','Reproduce: `PYTHONPATH=src:. .venv-hmm312/bin/python -m research.market_regime.spy_us_core.describe`']
    text='\n'.join(lines)+'\n'
    (run.path/'RESULTS.md').write_text(text)
    (ROOT/'research/market_regime/SPY_REGIME_PERFORMANCE.md').write_text(text)
    print(out[['variant','regime','n_raw_days','annualized_conditional_mean','raw_annualized_volatility','sharpe','worst_episode_drawdown','sufficient']].to_string(index=False))
    print(run.path)

if __name__=='__main__': main()
