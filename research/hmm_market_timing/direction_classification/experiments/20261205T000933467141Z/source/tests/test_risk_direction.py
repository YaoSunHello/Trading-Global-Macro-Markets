import numpy as np
from numpy.testing import assert_allclose
from research_library.risk_direction import risk_direction_labels,state_direction_probabilities


def test_labels_use_relative_volatility_and_include_band_boundaries():
    assert risk_direction_labels(np.ones(5),[.25,.64,1,1.44,4]).tolist()==['decrease','stable','stable','stable','increase']
    assert risk_direction_labels([.04],[.09])[0]=='increase'


def test_empirical_probabilities_match_known_distribution_and_permutation():
    q=np.full((5,3),1/3);qt=np.array([[.8,.1,.1],[.1,.2,.7]])
    y=np.array([.25,.64,1,1.44,4]);v=np.array([1,1])
    p=state_direction_probabilities(q,y,qt,v)
    assert_allclose(p,[[.2,.6,.2],[.2,.6,.2]])
    perm=[2,0,1]
    assert_allclose(p,state_direction_probabilities(q[:,perm],y,qt[:,perm],v))


def test_forecast_uses_current_risk_and_is_prefix_invariant():
    q=np.tile([.7,.2,.1],(10,1));y=np.ones(10)
    qt=np.tile([.2,.3,.5],(3,1));v=np.array([.25,1,4])
    p=state_direction_probabilities(q,y,qt,v)
    assert_allclose(p,[[0,0,1],[0,1,0],[1,0,0]])
    assert_allclose(p[:2],state_direction_probabilities(q,y,qt[:2],v[:2]))
