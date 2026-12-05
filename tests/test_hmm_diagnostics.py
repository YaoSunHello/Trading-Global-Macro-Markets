import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from research_library.validation import paired_ratio_bootstrap,paired_block_mean
from research_library.turning_points import retrospective_turning_points


def test_identical_strategies_have_exactly_zero_paired_ratio_difference():
    x=np.array([.01,-.02,.03,-.01,.005]*20)
    out=paired_ratio_bootstrap(np.column_stack([x,x]),block_length=5,draws=200)
    assert_allclose(out['difference'],0)
    assert_allclose(out['difference_draws'],0)
    assert_allclose(out['interval'],0)
    expected=x.mean()/np.sqrt(np.mean(np.minimum(x,0)**2))*np.sqrt(252)
    assert_allclose(out['observed'][0,1],expected)


def test_pairing_and_shared_bootstrap_generator_keep_original_mean_contract():
    x=np.array([1.,np.nan,3.,5.,7.]);out=paired_block_mean(np.column_stack([x,2*x]),block_length=2,draws=300,seed=19)
    assert_allclose(out['draws'][:,1],2*out['draws'][:,0])
    # Independent manual replay of original sampling order.
    rng=np.random.default_rng(19); estimates=[]
    for begin in range(0,300,128):
        n=min(128,300-begin);starts=rng.integers(5,size=(n,3))
        indices=((starts[...,None]+np.arange(2))%5).reshape(n,-1)[:,:5]
        estimates.extend(np.nanmean(x[indices],axis=1))
    assert_allclose(out['draws'][:,0],estimates)


def test_pivots_have_later_confirmation_and_no_unconfirmed_end_extremum():
    dates=pd.bdate_range('2020-01-01',periods=7)
    prices=pd.Series([100.,120.,115.,100.,90.,100.,105.],index=dates)
    out=retrospective_turning_points(prices,.10)
    peak=out[out.kind.eq('peak')].iloc[0]
    trough=out[out.kind.eq('trough')].iloc[-1]
    assert peak.pivot_date==dates[1] and peak.confirmation_date==dates[3]
    assert trough.pivot_date==dates[4] and trough.confirmation_date==dates[5]
    assert (out.confirmation_date>=out.pivot_date).all()
    assert dates[-1] not in out.pivot_date.to_list()


def test_probability_replacement_preserves_core_and_sleeve_mass():
    from research.hmm_market_timing.diagnostics import targets_from_probabilities,REGIMES
    weights=pd.DataFrame({'regime':REGIMES,'fit_id':['fit-000']*5,'ETF01':[1.,0.,0.,0.,0.],
                          'ETF02':[0.,1.,0.,0.,0.],'CASH':[0.,0.,1.,1.,1.]})
    row={'date':pd.Timestamp('2020-01-02'),'fit_id':'fit-000','observation_complete':True}
    row.update({'p_'+r:p for r,p in zip(REGIMES,[.2,.3,.1,.1,.3])})
    out=targets_from_probabilities(pd.DataFrame([row]),weights,['ETF01','ETF02','SPY','CASH'])
    assert_allclose(out.iloc[0].to_numpy(),[.1,.15,.5,.25])


def test_timing_audit_retains_unmatched_and_never_reuses_a_shift():
    from research.hmm_market_timing.diagnostics import match_events
    cal=pd.bdate_range('2020-01-01',periods=150)
    pivots=pd.DataFrame({'kind':['peak','peak'],'pivot_date':[cal[20],cal[30]],'confirmation_date':[cal[25],cal[35]]})
    state=pd.Series(False,index=cal);state.iloc[22:]=True
    events=pd.DataFrame({'state':[True],'fit_boundary':[False]},index=[cal[22]])
    out=match_events(pivots,events,state,cal,True)
    assert out.matched.tolist()==[True,False]
    assert out.lag.iloc[0]==2


def test_recent_pivot_is_marked_censored_instead_of_a_full_followup_failure():
    from research.hmm_market_timing.diagnostics import match_events
    cal=pd.bdate_range('2020-01-01',periods=100)
    pivots=pd.DataFrame({'kind':['peak'],'pivot_date':[cal[90]],'confirmation_date':[cal[95]]})
    events=pd.DataFrame({'state':pd.Series(dtype=bool),'fit_boundary':pd.Series(dtype=bool)},index=pd.DatetimeIndex([]))
    result=match_events(pivots,events,pd.Series(False,index=cal),cal,True)
    assert result.right_censored.iloc[0] and result.followup_sessions.iloc[0]==9
    assert not result.matched.iloc[0]
