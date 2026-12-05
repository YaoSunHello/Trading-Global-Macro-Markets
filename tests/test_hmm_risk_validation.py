import numpy as np
import pandas as pd
from numpy.testing import assert_allclose
from research_library.risk_validation import (
    forward_risk_targets, canonical_risk_states, canonical_probabilities,
    state_risk_score, forecast_losses, sustained_risk_events,
    confirmed_warnings, match_risk_events,
)


def test_target_clock_gap_and_future_perturbation():
    dates=pd.bdate_range('2020-01-01',periods=8)
    p=pd.Series([100,110,99,120,130,140,150,160.],index=dates)
    f=forward_risk_targets(p,2)
    assert_allclose(f.variance.iloc[0],126*np.sum(np.log([1.1,.9])**2))
    assert_allclose(f.drawdown.iloc[0],-.1)
    assert f.target_end.iloc[0]==dates[2]
    changed=p.copy();changed.iloc[5:]*=10
    pd.testing.assert_frame_equal(f.iloc[:3],forward_risk_targets(changed,2).iloc[:3])
    p.iloc[2]=np.nan
    assert forward_risk_targets(p,2).variance.iloc[:3].isna().all()
    assert f.variance.iloc[-2:].isna().all()


def test_state_permutation_invariance_and_exact_ties():
    q=np.array([[.8,.1,.1],[.1,.8,.1],[.2,.2,.6]])
    y=np.array([.01,.1,.05]);mu=np.array([[0,1],[1,2],[2,3.]])
    var=np.ones((3,2));perm=np.array([2,0,1])
    a=canonical_risk_states(q,y,mu,var)
    b=canonical_risk_states(q[:,perm],y,mu[perm],var[perm])
    assert_allclose(canonical_probabilities(q,a),canonical_probabilities(q[:,perm],b))
    assert_allclose(state_risk_score(q,a),state_risk_score(q[:,perm],b))
    tied=np.full((4,3),1/3)
    m=canonical_risk_states(tied,np.ones(4),np.zeros((3,2)),var)
    assert len(m['groups'])==1
    assert_allclose(canonical_probabilities(tied,m),np.tile([1,0,0],(4,1)))


def test_losses_are_proper_and_have_no_brier_clipping():
    good=forecast_losses([.04,.09],[.04,.09],[0,1],[0,1])
    assert_allclose(good['qlike'],0);assert_allclose(good['brier'],0)
    poor=forecast_losses([.04,.09],[.1,.01],[0,1],[1,0])
    assert (poor['qlike']>0).all();assert_allclose(poor['brier'],1)
    assert np.isfinite(poor['log_loss']).all()


def test_event_confirmation_freezes_threshold_and_never_backdates_warning():
    v=np.r_[np.zeros(3),np.ones(8)*3,np.zeros(7)]
    high=np.ones(len(v))*2;low=np.ones(len(v))
    high[4:]=4  # changing a refit threshold cannot kill a pending crossing
    ev=sustained_risk_events(v,high,low)
    assert len(ev)==1 and ev.onset.iloc[0]==3 and ev.confirmation.iloc[0]==7
    w=confirmed_warnings(v>2)
    assert np.flatnonzero(w.entry).tolist()==[5]
    prefix=confirmed_warnings((v>2)[:7]);pd.testing.assert_frame_equal(prefix,w.iloc[:7])


def test_one_to_one_event_matching_retains_misses_and_censors_boundaries():
    n=100;w=confirmed_warnings(np.r_[np.zeros(28),np.ones(4),np.zeros(68)].astype(bool))
    ev=pd.DataFrame(dict(onset=[2,30,40,80],confirmation=[6,34,44,84],end=[10,35,45,90],gap_censored=False,threshold_only=False))
    out,unused=match_risk_events(ev,w,np.ones(n,bool),window=10)
    assert out.censored.tolist()==[True,False,False,False]
    assert out.matched.tolist()==[False,True,False,False]
    assert out.lag.iloc[1]==0 and not unused


def test_calibrator_artifact_reconstructs_out_of_sample_prediction():
    from research_library.risk_validation import FixedRiskModel
    rng=np.random.default_rng(7);x=rng.normal(size=(120,4));y=np.exp(.1+x[:,0]*.2)
    model=FixedRiskModel('variance').fit(x[:100],y[:100]);a=model.artifact()
    z=(x[100:]-a['scaler_mean'])/a['scaler_scale']
    reconstructed=np.exp(z@np.array(a['coefficients'])+a['intercept'])*a['smearing']
    assert_allclose(model.predict(x[100:]),reconstructed)


def test_fold_predictions_do_not_use_unmatured_training_or_future_targets(tmp_path):
    from types import SimpleNamespace
    from research.hmm_market_timing.risk_filter_validation.run import calibrate_fold,FEATURES,CONTROL_NAMES
    rng=np.random.default_rng(19);dates=pd.bdate_range('2018-01-01',periods=230)
    x=pd.DataFrame(rng.normal(size=(230,10)),index=dates,columns=FEATURES)
    controls=pd.DataFrame(rng.normal(size=(230,5)),index=dates,columns=CONTROL_NAMES)
    prices=pd.Series(100*np.exp(np.cumsum(rng.normal(0,.01,230))),index=dates)
    targets={h:forward_risk_targets(prices,h) for h in [21,5]}
    for f in targets.values():f['mature_at']=pd.to_datetime(f.target_end,utc=True)+pd.Timedelta(days=1,hours=5)
    cutoff=dates[190].tz_localize('UTC')+pd.Timedelta(hours=14,minutes=30)
    p=dict(startprob=np.full(5,.2),transmat=np.eye(5)*.9+np.ones((5,5))*.02,
           means=rng.normal(size=(5,10)),variances=np.ones((5,10)),scaler_mean=np.zeros(10),scaler_scale=np.ones(10))
    a=tmp_path/'a';b=tmp_path/'b';a.mkdir();b.mkdir()
    first,_=calibrate_fold(x.iloc[:190],x.iloc[190:210],p,controls,targets,cutoff,'synthetic',SimpleNamespace(path=a),'test')
    changed={h:f.copy() for h,f in targets.items()}
    for f in changed.values():
        unknown=f.mature_at.ge(cutoff)|f.mature_at.isna()
        f.loc[unknown,'variance']=999;f.loc[unknown,'drawdown']=-.99
    second,_=calibrate_fold(x.iloc[:190],x.iloc[190:210],p,controls,changed,cutoff,'synthetic',SimpleNamespace(path=b),'test')
    cols=[c for c in first if c.startswith(('baseline_','hmm_','canonical_q'))]+['risk_score']
    pd.testing.assert_frame_equal(first[cols],second[cols])
