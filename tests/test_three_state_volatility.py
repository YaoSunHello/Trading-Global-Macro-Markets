import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from research_library.validation import paired_forecast_loss_test


def test_one_sided_test_direction_and_calendar_gaps():
    improvement=np.full(150,-.2);improvement[50:60]=np.nan
    a=paired_forecast_loss_test(improvement,block_length=21,draws=500)
    b=paired_forecast_loss_test(-improvement,block_length=21,draws=500)
    assert a['reject_h0'] and a['upper_bound']<0 and a['p_value']<.05
    assert not b['reject_h0'] and b['upper_bound']>0 and b['p_value']>.95
    assert a['calendar_rows']==150 and a['n']==140
    zero=paired_forecast_loss_test(np.zeros(150),block_length=21,draws=500)
    assert not zero['reject_h0'] and zero['upper_bound']==0


def test_three_state_risk_mapping_ignores_unavailable_future_labels():
    from research.hmm_market_timing.three_state_volatility.run import map_future_risk
    from research_library.risk_validation import state_risk_score
    rng=np.random.default_rng(7);idx=pd.bdate_range('2015-01-01',periods=150)
    train=pd.DataFrame(rng.normal(size=(150,10)),index=idx)
    q=rng.dirichlet([1,1,1],size=150)
    target=pd.DataFrame({'variance':rng.uniform(.01,.1,150),'complete':True,
        'mature_at':pd.to_datetime(idx,utc=True)+pd.Timedelta(days=30)},index=idx)
    cutoff=idx[-1].tz_localize('UTC')+pd.Timedelta(hours=21,minutes=1)
    params={'means':rng.normal(size=(3,10)),'variances':np.ones((3,10))}
    a,mask=map_future_risk(train,q,target,cutoff,params,np.zeros(10),np.ones(10))
    altered=target.copy();altered.loc[~mask,'variance']=999
    b,mask2=map_future_risk(train,q,altered,cutoff,params,np.zeros(10),np.ones(10))
    assert_allclose(state_risk_score(q,a),state_risk_score(q,b))
    assert (target.loc[mask,'mature_at']<cutoff).all()
    assert mask.sum()<150
