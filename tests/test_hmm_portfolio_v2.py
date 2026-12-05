import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from research_library.portfolio import training_regime_sleeves,native_index_portfolio,_trade


def test_training_sleeves_ignore_future_winners_and_label_return_start():
    dates=pd.bdate_range('2020-01-01',periods=20)
    r=pd.DataFrame({'a':np.tile([.01,.02],10),'b':np.tile([.001,-.002],10),'c':np.tile([.002,-.001],10)},index=dates)
    labels=pd.Series(['A','B']*10,index=dates);cash=pd.Series(0.,index=dates)
    a,_=training_regime_sleeves(r,labels,cash,dates[9],['A','B'],minimum_observations=3,minimum_episodes=2,top_k=1)
    r.loc[dates[10]:,'b']=10.
    b,diag=training_regime_sleeves(r,labels,cash,dates[9],['A','B'],minimum_observations=3,minimum_episodes=2,top_k=1)
    pd.testing.assert_frame_equal(a,b)
    assert all(pd.Timestamp(x)<=dates[9] for x in diag.last_return_end.dropna())
    # A first appears on Jan 1; its owned returns end at even-index label B dates.
    assert diag.loc[(diag.regime=='A')&(diag.asset=='a'),'n'].iloc[0]==5


def test_next_close_lag_drift_and_self_financing_costs():
    dates=pd.bdate_range('2020-01-01',periods=5)
    r=pd.DataFrame({'a':[0.,.5,.1,0.,0.]},index=dates);cash=pd.Series(0.,index=dates)
    target=pd.DataFrame({'a':1.,'CASH':0.},index=dates)
    out=native_index_portfolio(r,cash,target,dates[0],dates[-1],overlay=False,buy_hold=True,cost_fraction=.01)
    # The +50% return on fill day is NOT earned; the following +10% is.
    assert_allclose(out['curve'].equity.iloc[1],1/1.01)
    assert_allclose(out['curve'].equity.iloc[2],1.1/1.01)
    assert (pd.to_datetime(out['trades'].decision_date)<pd.to_datetime(out['trades'].date)).all()
    holdings=np.array([.5,.5]);new,cost,turn=_trade(holdings,np.array([1.,0.]),.01)
    assert_allclose(new.sum()+cost,1.)
    assert new.min()>=0


def test_portfolio_future_returns_do_not_change_prior_orders_or_equity():
    dates=pd.bdate_range('2020-01-01',periods=90)
    rng=np.random.default_rng(4)
    r=pd.DataFrame({'a':rng.normal(.0002,.01,90)},index=dates);cash=pd.Series(0.,index=dates)
    targets=pd.DataFrame({'a':1.,'CASH':0.},index=dates)
    args=dict(cash=cash,targets=targets,start=dates[25],end=dates[-1])
    a=native_index_portfolio(r,**args)
    changed=r.copy();changed.iloc[65:]=-.3
    b=native_index_portfolio(changed,**args)
    pd.testing.assert_frame_equal(a['curve'].loc[:dates[64]],b['curve'].loc[:dates[64]])
    pd.testing.assert_frame_equal(a['decisions'].loc[a['decisions'].date<=dates[64]].reset_index(drop=True),
                                  b['decisions'].loc[b['decisions'].date<=dates[64]].reset_index(drop=True))
