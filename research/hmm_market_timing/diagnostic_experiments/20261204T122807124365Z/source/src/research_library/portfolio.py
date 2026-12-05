"""Restricted normalized-return index research, not a multi-currency broker."""
from __future__ import annotations
import numpy as np
import pandas as pd


def training_regime_sleeves(returns,labels,cash,cutoff,regimes,minimum_observations=250,minimum_episodes=3,top_k=3):
    """Rank only completed training returns, labeled at interval START."""
    cutoff=pd.Timestamp(cutoff)
    owner=labels.shift(1).reindex(returns.index)
    episode=labels.ne(labels.shift()).cumsum().shift(1).reindex(returns.index)
    weights=pd.DataFrame(0.,index=regimes,columns=[*returns.columns,'CASH'])
    rows=[]
    for regime in regimes:
        for asset in returns:
            mask=(returns.index<=cutoff)&owner.eq(regime)&returns[asset].notna()&cash.notna()
            values=(returns[asset]-cash).loc[mask]
            count=len(values); episodes=int(episode.loc[mask].nunique())
            sd=values.std(ddof=1)
            score=float(values.mean()/sd*np.sqrt(252)) if count>1 and sd>1e-12 else np.nan
            rows.append(dict(regime=regime,asset=asset,n=count,episodes=episodes,sharpe=score,
                             eligible=bool(count>=minimum_observations and episodes>=minimum_episodes and np.isfinite(score)),
                             last_return_end=str(returns.index[mask][-1].date()) if count else None))
        ranked=pd.DataFrame([r for r in rows if r['regime']==regime and r['eligible']]).sort_values(
            ['sharpe','asset'],ascending=[False,True]) if any(r['regime']==regime and r['eligible'] for r in rows) else pd.DataFrame()
        if len(ranked)>=top_k:
            weights.loc[regime,ranked.head(top_k).asset]=1/top_k
        else: weights.loc[regime,'CASH']=1.
    return weights,pd.DataFrame(rows)


def _trade(holdings,target,cost_fraction):
    """Self-financing proportional-cost rebalance; cost charged on buys AND sells."""
    wealth=float(holdings.sum())
    lo,hi=wealth*(1-2*cost_fraction),wealth
    for _ in range(60):
        mid=(lo+hi)/2
        traded=np.abs(target[:-1]*mid-holdings[:-1]).sum()
        if mid+cost_fraction*traded>wealth: hi=mid
        else: lo=mid
    after=(lo+hi)/2
    desired=target*after
    delta=desired[:-1]-holdings[:-1]
    cost=cost_fraction*np.abs(delta).sum()
    if desired[-1]<-1e-10 or not np.isclose(after+cost,wealth,rtol=1e-10):
        raise RuntimeError('Non-self-financing trade')
    return desired,float(cost),float(np.abs(delta).sum()/wealth)


def native_index_portfolio(returns,cash,targets,start,end,overlay=True,buy_hold=False,
                           cost_fraction=.001,trade_band=.04,volatility_lookback=21,
                           volatility_ceiling=.10,rebalance_every=21):
    """Fractional native-return index simulation, next-valuation-close targets.

    This intentionally omits FX and actual asynchronous venue execution.
    targets are indexed by allowed decision dates, columns asset IDs + CASH.
    Missing observations never become fabricated asset returns.
    """
    if not 0<=cost_fraction<.1 or not 0<=trade_band<1 or not 0<volatility_ceiling or volatility_lookback<2:
        raise ValueError('Invalid portfolio constants')
    columns=list(returns.columns)+['CASH']
    targets=targets.reindex(columns=columns)
    if targets.isna().any().any() or (targets<0).any().any() or not np.allclose(targets.sum(axis=1),1):
        raise ValueError('Targets must be finite long-only fully allocated weights')
    all_dates=returns.index
    days=all_dates[(all_dates>=pd.Timestamp(start))&(all_dates<=pd.Timestamp(end))]
    holdings=np.zeros(len(columns));holdings[-1]=1.
    pending=None;records=[];trades=[];decisions=[];positions=[]
    for ordinal,day in enumerate(days):
        old_wealth=float(holdings.sum())
        r=returns.loc[day].to_numpy(dtype=float)
        if (np.isnan(r)&(holdings[:-1]>1e-12)).any(): raise ValueError(f'Missing held-asset return at {day}')
        if not np.isfinite(cash.loc[day]): raise ValueError('Missing cash accrual')
        holdings[:-1]*=1+np.nan_to_num(r,nan=0.)
        holdings[-1]*=1+cash.loc[day]
        cost=turnover=0.
        if pending is not None:
            if pd.Timestamp(pending['decision_date'])>=day: raise RuntimeError('Decision filled without lag')
            if returns.loc[day,returns.columns[pending['target'][:-1]>1e-12]].isna().any():
                raise ValueError('Unpriced order target')
            before=holdings.copy()
            holdings,cost,turnover=_trade(holdings,pending['target'],cost_fraction)
            trades.append(dict(date=day,decision_date=pending['decision_date'],reason=pending['reason'],cost=cost,turnover=turnover))
            for asset,change in zip(columns[:-1],holdings[:-1]-before[:-1]):
                if abs(change)>1e-12:positions.append(dict(date=day,kind='trade_notional',asset=asset,value=float(change)))
            pending=None
        wealth=float(holdings.sum());current=holdings/wealth
        for asset,weight in zip(columns,current):positions.append(dict(date=day,kind='weight',asset=asset,value=float(weight)))
        records.append(dict(date=day,equity=wealth,net_return=wealth/old_wealth-1,cost=cost,turnover=turnover,
                            cash_weight=float(current[-1])))
        formation=(ordinal%rebalance_every==0) and (not buy_hold or ordinal==0)
        proposed=None;reason=None;estimated_vol=np.nan;scale=1.
        if formation and day in targets.index:
            proposed=targets.loc[day].to_numpy();reason='formation'
        elif overlay and not buy_hold:
            proposed=current.copy();reason='risk_reduction'
        if proposed is not None:
            if overlay:
                use=proposed[:-1]>1e-12
                history=returns.loc[:day].iloc[-volatility_lookback:,use]
                if len(history)<volatility_lookback or history.isna().any().any():
                    # This is a predeclared safety fallback, not fitted imputation.
                    proposed=np.zeros(len(columns));proposed[-1]=1.;scale=0.;reason='risk_history_unavailable'
                elif use.any():
                    covariance=history.cov().to_numpy()*252
                    estimated_vol=float(np.sqrt(max(0.,proposed[:-1][use]@covariance@proposed[:-1][use])))
                    scale=min(1.,volatility_ceiling/estimated_vol) if estimated_vol>0 else 1.
                    proposed=proposed.copy();proposed[:-1]*=scale;proposed[-1]=1-proposed[:-1].sum()
            difference=float(np.max(np.abs(proposed-current)))
            should_trade=(formation and difference>trade_band) or (reason!='formation' and scale<1-1e-10 and difference>1e-8)
            if should_trade and ordinal<len(days)-1:
                pending=dict(target=proposed,decision_date=day,reason=reason)
            decisions.append(dict(date=day,reason=reason,formation=formation,estimated_vol=estimated_vol,
                                  risk_scale=scale,max_weight_difference=difference,order_queued=bool(should_trade and ordinal<len(days)-1)))
    return dict(curve=pd.DataFrame(records).set_index('date'),trades=pd.DataFrame(trades),
                positions=pd.DataFrame(positions),decisions=pd.DataFrame(decisions))
