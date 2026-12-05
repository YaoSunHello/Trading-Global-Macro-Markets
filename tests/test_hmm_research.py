import itertools

import numpy as np
import pandas as pd
from numpy.testing import assert_allclose

from research_library.hmm import bounded_feature_carry, causal_hmm_filter, forecast_probabilities, sequence_lengths


def test_carry_cannot_use_future_or_cross_noneligible_gap():
    x = pd.DataFrame({'x': [np.nan, 2., np.nan, np.nan, 99., np.nan, np.nan, np.nan]})
    eligible = pd.DataFrame({'x': [False, False, True, True, False, False, True, True]})
    y, flags = bounded_feature_carry(x, eligible)
    assert y.x.iloc[2] == 2 and flags.x.sum() == 1
    assert y.x.iloc[[0, 3, 5, 6, 7]].isna().all()
    prefix, _ = bounded_feature_carry(x.iloc[:4], eligible.iloc[:4])
    pd.testing.assert_frame_equal(prefix, y.iloc[:4])


def test_filter_matches_brute_force_prefix_probabilities():
    x = np.array([[-1.], [.3], [1.4], [-.2]])
    p = np.array([.6, .4]); a = np.array([[.9, .1], [.3, .7]])
    mu = np.array([[-1.], [1.]]); var = np.array([[.7], [1.2]])
    probs, _ = causal_hmm_filter(x, p, a, mu, var)
    for n in range(1, 5):
        total = np.zeros(2)
        for path in itertools.product(range(2), repeat=n):
            weight = p[path[0]]
            for t, state in enumerate(path):
                if t: weight *= a[path[t-1], state]
                weight *= np.exp(-.5 * (x[t, 0]-mu[state, 0])**2/var[state, 0]) / np.sqrt(2*np.pi*var[state, 0])
            total[path[-1]] += weight
        assert_allclose(probs[n-1], total / total.sum())
    prefix, _ = causal_hmm_filter(x[:2], p, a, mu, var)
    assert_allclose(prefix, probs[:2])
    suffix, _ = causal_hmm_filter(x[2:], p, a, mu, var, prior=probs[1])
    assert_allclose(suffix, probs[2:])


def test_missing_session_propagates_and_sequence_lengths_preserve_breaks():
    a = np.array([[.8, .2], [.1, .9]])
    p = np.array([1., 0.]); mu = np.array([[0.], [2.]]); var = np.ones((2, 1))
    out, ll = causal_hmm_filter([[np.nan], [np.nan]], p, a, mu, var, prior=p)
    assert_allclose(out[0], p @ a)
    assert_allclose(out[1], p @ a @ a)
    assert np.isnan(ll).all()
    assert sequence_lengths([False, True, True, False, True, False]) == [2, 1]
    assert_allclose(forecast_probabilities(p, a, 2), p @ a @ a)


def test_walk_forward_fits_end_before_forecast_and_future_changes_do_not_change_earlier_outputs(tmp_path):
    from types import SimpleNamespace
    from research.hmm_market_timing.run import CONFIG, walk_forward
    from threadpoolctl import threadpool_limits

    rng = np.random.default_rng(7)
    index = pd.bdate_range('2010-01-01', periods=180)
    state = (np.arange(180) // 20) % 2
    frame = pd.DataFrame({'a': state*4 + rng.normal(0, .3, 180),
                          'b': state*2 + rng.normal(0, .3, 180)}, index=index)
    labels = pd.Series(np.where(state, 'GOLDILOCKS', 'EARLY_RECESSION'), index=index)
    config = {**CONFIG, 'states': 2, 'min_train': 100, 'refit_sessions': 40, 'n_iter': 300}
    def run(path):
        path.mkdir()
        return SimpleNamespace(path=path, write_json=lambda *args: None)
    changed = frame.copy()
    changed.iloc[150:] += 50
    with threadpool_limits(limits=1):
        original, records = walk_forward(frame, labels, run(tmp_path/'first'), config)
        perturbed, _ = walk_forward(changed, labels, run(tmp_path/'second'), config)
    cols = ['date', 'horizon'] + ['p_'+label for label in config['labels']]
    pd.testing.assert_frame_equal(original.loc[original.date < index[150], cols].reset_index(drop=True),
                                  perturbed.loc[perturbed.date < index[150], cols].reset_index(drop=True))
    assert all(pd.Timestamp(r['training_end']) < pd.Timestamp(r['evaluation_start']) for r in records)
    assert all((tmp_path/'first'/r['artifact']).exists() for r in records)
