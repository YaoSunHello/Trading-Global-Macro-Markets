import numpy as np
import pytest
from numpy.testing import assert_allclose

from research_library.validation import paired_block_mean


def test_block_bootstrap_preserves_pairing_and_missing_calendar_rows():
    x=np.array([[1., 2.], [np.nan, np.nan], [3., 6.], [5., 10.], [7., 14.]])
    output=paired_block_mean(x,block_length=2,draws=300,seed=19)
    assert_allclose(output['mean'],[4.,8.])
    assert_allclose(output['draws'][:,1],2*output['draws'][:,0])
    repeat=paired_block_mean(x,block_length=2,draws=300,seed=19)
    assert_allclose(output['draws'],repeat['draws'])


def test_constant_statistic_has_exact_interval_and_invalid_inputs_fail():
    result=paired_block_mean(np.ones((30,2)),block_length=5,draws=100)
    assert_allclose(result['interval'],1)
    with pytest.raises(ValueError): paired_block_mean(np.full((5,1),np.nan))
    with pytest.raises(ValueError): paired_block_mean(np.ones((5,1)),block_length=6)


def test_common_origins_exclude_a_date_if_any_horizon_target_is_missing():
    import pandas as pd
    from research.hmm_market_timing.horizon_comparison import common_sample
    date=pd.Timestamp('2020-01-02'); later=pd.Timestamp('2020-01-03')
    data=pd.DataFrame({'date':[date,date,later,later],'horizon':[1,5,1,5],
                       'brier_hmm':[.1,.2,.3,np.nan]})
    result=common_sample(data,[1,5])
    assert result.date.unique().tolist()==[date]
    assert len(result)==2


def test_projection_uses_saved_origin_fit_and_future_labels_only_to_score(tmp_path):
    import pandas as pd
    from research.hmm_market_timing.horizon_comparison import project_horizons
    from research.hmm_market_timing.run import sha
    cal=pd.bdate_range('2020-01-01',periods=15)
    old=pd.DataFrame({'horizon':[1],'date':[cal[1]],'fit_id':['fit-000'],
        'current_label':['GOLDILOCKS'],'observation_complete':[True],
        'filtered_state_0':[1.],'filtered_state_1':[0.],
        'base_GOLDILOCKS':[.5],'base_EARLY_RECESSION':[.5]})
    transition=np.array([[.9,.1],[.2,.8]])
    path=tmp_path/'fit-000.npz'
    np.savez(path,labels=np.array(['GOLDILOCKS','EARLY_RECESSION']),transmat=transition,label_map=np.eye(2))
    fits=[{'artifact':path.name,'fit_id':'fit-000','artifact_sha256':sha(path),'training_end':str(cal[0].date())}]
    labels=pd.Series('GOLDILOCKS',index=cal)
    a,_=project_horizons(old,labels,pd.DataFrame(index=cal),fits,tmp_path,horizons=[5])
    labels.iloc[6]='EARLY_RECESSION'
    b,_=project_horizons(old,labels,pd.DataFrame(index=cal),fits,tmp_path,horizons=[5])
    assert a.target_date.iloc[0]==cal[6]
    assert_allclose(a[['p_GOLDILOCKS','p_EARLY_RECESSION']],b[['p_GOLDILOCKS','p_EARLY_RECESSION']])
    assert a.brier_hmm.iloc[0]!=b.brier_hmm.iloc[0]
    assert_allclose(a[['p_GOLDILOCKS','p_EARLY_RECESSION']].to_numpy()[0],np.array([1.,0.])@np.linalg.matrix_power(transition,5))
