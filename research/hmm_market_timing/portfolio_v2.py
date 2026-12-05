"""Exploratory native-currency ETF index portfolio, with FX intentionally omitted."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json
from importlib.metadata import version

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import yaml

from research.hmm_market_timing.run import STUDY,ROOT,sha
from research.hmm_market_timing.horizon_comparison import SOURCE as HMM_SOURCE
from research.market_regime.performance_data import bill_returns
from research.market_regime.performance_spec import PerformanceSpec
from research_library import resolve_component
from signal_backtest.provenance import FrozenRun,frame_hash

ETF_SOURCE=ROOT/'research/market_regime/actual_runs/20261125T231059Z-6fbd7372'
PROB_SOURCE=STUDY/'horizon_experiments/20261204T112019769699Z'


def load_inputs():
    identities=pd.read_csv(ETF_SOURCE/'identities.csv')
    identities=identities[identities.source_verified.eq(True)].copy()
    manifest=json.loads((ETF_SOURCE/'manifest.json').read_text())
    if sha(ETF_SOURCE/'manifest.json')!=json.loads((ETF_SOURCE/'SEALED.json').read_text())['manifest_sha256']:
        raise RuntimeError('Original ETF archive manifest changed')
    used=['identities.csv','inputs/risk_free.parquet','inputs/SPY_BENCHMARK_prices.parquet']
    used += ['inputs/'+i+'_prices.parquet' for i in identities.instrument_id]
    for name in used:
        if sha(ETF_SOURCE/name)!=manifest['artifacts'][name]: raise RuntimeError('Input changed: '+name)
    hmanifest=json.loads((HMM_SOURCE/'artifact_hashes.json').read_text())
    for name in ['labels.parquet','schedule.parquet','fitted_models.json']:
        if sha(HMM_SOURCE/name)!=hmanifest[name]: raise RuntimeError('HMM source changed')
    labels=pd.read_parquet(HMM_SOURCE/'labels.parquet').regime
    schedule=pd.read_parquet(HMM_SOURCE/'schedule.parquet')
    benchmark=pd.read_parquet(ETF_SOURCE/'inputs/SPY_BENCHMARK_prices.parquet')
    end=benchmark.loc[benchmark.level.notna()&benchmark.bar_status.eq('final'),'observation_date'].max()
    schedule=schedule.loc[:end].copy(); schedule.attrs={}
    prices=pd.DataFrame(index=schedule.index);audit=[]
    for row in list(identities.itertuples())+[type('Benchmark',(),dict(instrument_id='SPY',calendar='XNYS',listing_start='1993-01-29'))()]:
        name='SPY_BENCHMARK' if row.instrument_id=='SPY' else row.instrument_id
        f=pd.read_parquet(ETF_SOURCE/'inputs'/f'{name}_prices.parquet').sort_values('close_ts')
        # Preserve explicit missing/unfinished observations; as-of alignment does not skip them.
        f.loc[~f.bar_status.eq('final'),'level']=np.nan
        base=pd.DataFrame({'valuation_ts':pd.to_datetime(schedule['close'],utc=True)})
        aligned=pd.merge_asof(base.reset_index(names='date'),f[['close_ts','level']],
                              left_on='valuation_ts',right_on='close_ts',direction='backward')
        cal=xcals.get_calendar(row.calendar,start='1999-12-01',end=end+pd.Timedelta(days=10))
        expected=pd.merge_asof(base.reset_index(names='date'),pd.DataFrame({'expected_close':pd.to_datetime(cal.schedule['close'],utc=True)}),
                               left_on='valuation_ts',right_on='expected_close',direction='backward')
        good=aligned.close_ts.eq(expected.expected_close)&aligned.level.gt(0)
        listing=pd.Timestamp(row.listing_start)
        series=pd.Series(aligned.level.where(good).to_numpy(),index=schedule.index)
        series.loc[series.index<listing]=np.nan
        prices[row.instrument_id]=series
        active=(series.index>=listing)&(series.index>=pd.Timestamp(f.observation_date.min()))
        audit.append(dict(asset=row.instrument_id,calendar=row.calendar,first_valid=str(series.first_valid_index()),
                          last_valid=str(series.last_valid_index()),invalid_active_marks=int((series.isna()&active).sum()),
                          invalid_since_2016=int((series.isna()&active&(series.index>=pd.Timestamp('2016-04-13'))).sum())))
    events=pd.read_parquet(ETF_SOURCE/'inputs/risk_free.parquet')
    intervals=pd.DataFrame({'start_ts':schedule['close'].shift(),'end_ts':schedule['close'],
                            'calendar_days':schedule.index.to_series().diff().dt.days})
    cash=bill_returns(intervals.iloc[1:],events,schedule.index,PerformanceSpec()).risk_free.reindex(schedule.index)
    probs=pd.read_parquet(PROB_SOURCE/'forecasts.parquet')
    if sha(PROB_SOURCE/'forecasts.parquet')!=json.loads((PROB_SOURCE/'artifact_hashes.json').read_text())['forecasts.parquet']:
        raise RuntimeError('Probability inputs changed')
    fits=json.loads((HMM_SOURCE/'fitted_models.json').read_text())
    return prices,cash,labels.reindex(prices.index),probs,fits,schedule,identities,pd.DataFrame(audit),{name:sha(ETF_SOURCE/name) for name in used}


def prepare_panel(prices,cash,labels,probs):
    bad=pd.Series(False,index=prices.index)
    for asset in prices:
        first=prices[asset].first_valid_index()
        bad|=prices[asset].isna()&(prices.index>=first)
    removed=prices.index[bad]
    clean=prices.loc[~bad]
    # Cash accrues over omitted calendar intervals, not only displayed rows.
    group=np.searchsorted(clean.index.to_numpy(),prices.index.to_numpy(),side='left')
    compound=(1+cash).groupby(group).prod()-1
    aligned_cash=pd.Series(compound.reindex(range(len(clean))).to_numpy(),index=clean.index)
    returns=clean.pct_change(fill_method=None)
    return returns,aligned_cash,labels.reindex(clean.index),removed


def build_targets(returns,cash,labels,probs,fits,constants):
    regimes=['GOLDILOCKS','OVERHEATING','STAGFLATION','EARLY_RECESSION','LATE_RECESSION']
    component=resolve_component('training_regime_sleeves','1.0.0',dict(
        minimum_observations=constants['minimum_regime_observations'],minimum_episodes=constants['minimum_regime_episodes'],top_k=3))
    candidates=returns.drop(columns='SPY')
    sleeve_models={}; rank_frames=[];weights=[]
    for fit in fits:
        cutoff=pd.Timestamp(fit['training_end'])
        if cutoff>=returns.index[-1]:continue
        w,ranks=component(returns=candidates,labels=labels,cash=cash,cutoff=cutoff,regimes=regimes)
        sleeve_models[fit['fit_id']]=w
        ranks['fit_id']=fit['fit_id'];ranks['training_end']=cutoff
        ranks['training_input_hash']=frame_hash(candidates.loc[:cutoff])
        rank_frames.append(ranks)
        weights.append(w.reset_index(names='regime').assign(fit_id=fit['fit_id'],training_end=cutoff))
    series={}
    columns=[*returns.columns,'CASH']
    dates=sorted(set(probs.date)&set(returns.index))
    lookup={f['fit_id']:f for f in fits}
    for horizon,name in [(21,'hmm_1m'),(63,'hmm_3m')]:
        out=pd.DataFrame(0.,index=pd.DatetimeIndex(dates),columns=columns)
        f=probs[probs.horizon.eq(horizon)].set_index('date')
        for day in out.index:
            row=f.loc[day]
            if not row.observation_complete:
                out.loc[day]=np.nan;continue
            fit_id=row.fit_id
            assert pd.Timestamp(lookup[fit_id]['training_end'])<day
            w=sleeve_models[fit_id]
            p=row[['p_'+r for r in regimes]].to_numpy(dtype=float)
            blend=pd.Series(p@w.to_numpy(),index=w.columns)
            out.loc[day,blend.index]=.5*blend
            out.loc[day,'SPY']+=.5
        series[name]=out.dropna()
    rule=pd.DataFrame(0.,index=pd.DatetimeIndex(dates),columns=columns)
    origin=probs[probs.horizon.eq(21)].set_index('date')
    for day in rule.index:
        label=labels.loc[day]
        if label in regimes:
            w=sleeve_models[origin.loc[day,'fit_id']].loc[label]
            rule.loc[day,w.index]=w
        else:rule.loc[day,'CASH']=1.
    series['rule_top3']=rule
    spy=pd.DataFrame(0.,index=rule.index,columns=columns);spy['SPY']=1.
    series['spy']=spy
    return series,pd.concat(rank_frames,ignore_index=True),pd.concat(weights,ignore_index=True),component.provenance()


def metrics(curve,cash,initial=1.,start=None):
    from signal_backtest.reporting import _metrics,ReportingSpec
    from research.market_regime.analysis import sharpe
    start=curve.index[0]-pd.Timedelta(days=1) if start is None else start
    m,_=_metrics(curve.equity,initial,start,ReportingSpec())
    m['sharpe']=sharpe(curve.net_return-cash.reindex(curve.index))
    m['calmar']=m['cagr']/abs(m['maximum_drawdown']) if m['maximum_drawdown']<0 and m['cagr'] is not None else np.nan
    equity=np.r_[initial,curve.equity.to_numpy()]
    underwater=equity[1:]<np.maximum.accumulate(equity)[1:]*(1-1e-12)
    longest=run=0
    for v in underwater:
        run=run+1 if v else 0;longest=max(longest,run)
    m['underwater_fraction']=float(underwater.mean())
    m['longest_underwater_observations']=int(longest)
    m['underwater_observations']=int(underwater.sum())
    years=(curve.index[-1]-start).days/365.25
    m['annualized_one_way_turnover']=float(curve.turnover.sum()/years) if years>0 else np.nan
    m['cost_paid_index_units']=float(curve.cost.sum())
    m['mean_cash_weight']=float(curve.cash_weight.mean())
    return m


def report_chart(curves,path):
    from research_reporting import register_fonts,chart_style,export_chart
    import matplotlib.pyplot as plt
    register_fonts(ROOT/'assets/fonts')
    with chart_style(require_fonts=True):
        fig,axes=plt.subplots(2,1,figsize=(11,8))
        for name in ['hmm_1m','spy_buy_hold','rule_top3']:
            curve=curves[name];equity=curve.equity
            axes[0].plot(equity.index,equity,label=name)
            peak=pd.Series(np.maximum.accumulate(np.r_[1.,equity.to_numpy()])[1:],index=equity.index)
            axes[1].plot(equity.index,100*(equity/peak-1),label=name)
        axes[0].set(title='Native-currency return approximation · after modeled costs',ylabel='Growth of 1')
        axes[1].set(title='Drawdown from prior peak',ylabel='Drawdown (%)')
        for ax in axes:ax.legend(fontsize=8)
        export_chart(fig,path,source='Original frozen Yahoo ETF adjusted closes; FX omitted; lagged normalized-index execution',as_of=str(equity.index[-1].date()))
        plt.close(fig)


def execute():
    plan=yaml.safe_load((STUDY/'v2_study_plan.yaml').read_text());constants=plan['methodology']['constants']
    prices,cash,labels,probs,fits,schedule,identities,audit,source_hashes=load_inputs()
    returns,cash,labels,removed=prepare_panel(prices,cash,labels,probs)
    start=pd.Timestamp(probs.date.min());end=returns.index[-1]
    files=[Path(__file__),STUDY/'v2_study_plan.yaml',STUDY/'v2_data_requirements.yaml',STUDY/'v2_gap_assessment.json',
           STUDY/'v2_data_catalog.csv',ROOT/'research/components.yaml',ROOT/'src/research_library/portfolio.py',
           ROOT/'src/research_library/__init__.py',ROOT/'src/signal_backtest/provenance.py',ROOT/'src/signal_backtest/reporting.py',
           ROOT/'research/market_regime/analysis.py',ROOT/'research/market_regime/performance_data.py',
           ROOT/'src/research_reporting/__init__.py',ROOT/'yao-secret-theme.md']
    config={'plan':plan,'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in files},
            'dependencies':{p:version(p) for p in ['numpy','pandas','exchange-calendars','duckdb']}}
    inputs={'prices':frame_hash(prices),'cash':frame_hash(cash.to_frame()),'returns':frame_hash(returns),
            'labels':frame_hash(labels.to_frame()),'ETF_source_files':source_hashes,'HMM_source_manifest':sha(HMM_SOURCE/'artifact_hashes.json'),
            'probability_file':sha(PROB_SOURCE/'forecasts.parquet')}
    run=FrozenRun.create(STUDY/'v2_experiments'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'),config,inputs)
    for p in files:
        dest=run.path/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(p.read_bytes())
    print('Frozen v2 plan and inputs:',run.path,flush=True)
    prices.to_parquet(run.path/'prices.parquet');returns.to_parquet(run.path/'returns.parquet')
    cash.to_frame('cash').to_parquet(run.path/'cash.parquet');labels.to_frame('regime').to_parquet(run.path/'labels.parquet')
    audit.to_csv(run.path/'price_audit.csv',index=False);identities.to_csv(run.path/'identities.csv',index=False)
    run.write_json('removed_valuation_dates',[str(d.date()) for d in removed])
    targets,ranks,weights,sleeve_provenance=build_targets(returns,cash,labels,probs,fits,constants)
    ranks.to_csv(run.path/'training_rankings.csv',index=False);weights.to_csv(run.path/'regime_sleeves.csv',index=False)
    for name,frame in targets.items():frame.to_parquet(run.path/f'targets_{name}.parquet')
    run.write_json('sleeve_component',sleeve_provenance)
    specs={'hmm_1m':('hmm_1m',True,False),'rule_top3':('rule_top3',False,False),
           'spy_buy_hold':('spy',False,True),'hmm_3m':('hmm_3m',True,False),
           'hmm_1m_no_cap':('hmm_1m',False,False),'spy_vol_cap':('spy',True,False)}
    curves={};summaries=[];annual=[];episodes=[];exclude=[]
    for cost in [.001,.0025,.005]:
        component=resolve_component('native_index_portfolio','1.0.0',dict(cost_fraction=cost,trade_band=.04,
            volatility_lookback=21,volatility_ceiling=.10,rebalance_every=21))
        for name,(target,overlay,buy_hold) in specs.items():
            if cost!=.001 and name not in ['hmm_1m','rule_top3','spy_buy_hold']:continue
            result=component(returns=returns,cash=cash,targets=targets[target],start=start,end=end,overlay=overlay,buy_hold=buy_hold)
            curve=result['curve'];m=metrics(curve,cash);m.update(strategy=name,cost_fraction=cost)
            summaries.append(m)
            if cost==.001:
                curves[name]=curve
                for table,frame in result.items():frame.to_csv(run.path/f'{name}_{table}.csv')
                prev=curve.equity.shift().fillna(1.)
                for year,g in curve.groupby(curve.index.year):
                    annual.append(dict(strategy=name,year=int(year),**metrics(g,cash,initial=float(prev.loc[g.index[0]]))))
                owner=labels.reindex(curve.index).fillna('UNDEFINED')
                ep=owner.ne(owner.shift()).cumsum()
                for key,g in curve.groupby(ep):
                    episodes.append(dict(strategy=name,episode=int(key),regime=owner.loc[g.index[0]],start=str(g.index[0].date()),
                        end=str(g.index[-1].date()),**metrics(g,cash,initial=float(prev.loc[g.index[0]]))))
                for year in [2020,2022]:
                    r=curve.net_return.loc[curve.index.year!=year]
                    years=len(r)/252;wealth=float((1+r).prod())
                    exclude.append(dict(strategy=name,excluded_year=year,annualized_return=wealth**(1/years)-1))
        print('Completed cost scenario:',cost,flush=True)
    summary=pd.DataFrame(summaries);summary.to_csv(run.path/'metrics.csv',index=False)
    yearly=pd.DataFrame(annual);yearly.to_csv(run.path/'by_year.csv',index=False)
    pd.DataFrame(episodes).to_csv(run.path/'by_regime_episode.csv',index=False)
    excluded=pd.DataFrame(exclude);excluded.to_csv(run.path/'exclude_crash_year.csv',index=False)
    base=summary[summary.cost_fraction.eq(.001)].set_index('strategy')
    hmm=base.loc['hmm_1m'];spy=base.loc['spy_buy_hold'];rule=base.loc['rule_top3']
    gates=dict(drawdown_reduction_at_least_20pct=bool(abs(hmm.maximum_drawdown)<=.8*abs(spy.maximum_drawdown)),
        underwater_fraction_reduction_at_least_20pct=bool(hmm.underwater_fraction<=.8*spy.underwater_fraction),
        cagr_beats_rule=bool(hmm.cagr>rule.cagr),sharpe_beats_rule=bool(hmm.sharpe>rule.sharpe),calmar_beats_rule=bool(hmm.calmar>rule.calmar))
    for year in [2020,2022]:
        y=yearly[yearly.year.eq(year)].set_index('strategy')
        gates[f'drawdown_lower_than_SPY_{year}']=bool(abs(y.loc['hmm_1m','maximum_drawdown'])<abs(y.loc['spy_buy_hold','maximum_drawdown']))
        x=excluded[excluded.excluded_year.eq(year)].set_index('strategy')
        gates[f'return_advantage_vs_rule_excluding_{year}']=bool(x.loc['hmm_1m','annualized_return']>x.loc['rule_top3','annualized_return'])
    run.write_json('success_gates',{'gates':gates,'all_passed':all(gates.values()),'actual_unhedged_portfolio':False,
        'evaluation_start':str(start.date()),'evaluation_end':str(end.date()),'evaluation_observations':len(curves['hmm_1m']),
        'native_currency_approximation':True,'original_prior_top3_backtest_reproduced':False})
    assert all(c.index.equals(curves['spy_buy_hold'].index) for c in curves.values())
    report_chart(curves,run.path/'portfolio_comparison.png')
    run.verify({},inputs)
    assert all(sha(ROOT/name)==digest for name,digest in config['source_sha256'].items())
    run.write_json('artifact_hashes',{str(p.relative_to(run.path)):sha(p) for p in run.path.rglob('*') if p.is_file()})
    print(base[['cagr','maximum_drawdown','underwater_fraction','sharpe','calmar','annualized_one_way_turnover']].to_string(),flush=True)
    print(json.dumps(gates,indent=2),flush=True);print('Completed:',run.path,flush=True)
    return run.path


if __name__=='__main__': execute()
