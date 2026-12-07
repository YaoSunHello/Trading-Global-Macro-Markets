import numpy as np
import pandas as pd
from research_library.regime_forecast import FEATURES, REGIMES, holm, regime_dataset, walk_forward


def _frame(n=60):
    idx = pd.bdate_range('2020-01-01', periods=n)
    return pd.DataFrame(np.zeros((n, len(FEATURES))), index=idx, columns=FEATURES)


def test_age_target_and_gap_reset():
    f = _frame(10)
    labels = pd.Series(['GOLDILOCKS'] * 4 + ['OVERHEATING'] * 3 + ['UNDEFINED'] * 1 + ['OVERHEATING'] * 2, index=f.index)
    d = regime_dataset(f, labels, horizon=2)
    assert d.age.iloc[:7].tolist() == [1, 2, 3, 4, 1, 2, 3]
    assert np.isnan(d.age.iloc[7]) and d.age.iloc[8] == 1
    assert d.target.iloc[2] == 'OVERHEATING' and d.target.iloc[3] == 'OVERHEATING'


def test_walk_forward_uses_only_matured_rows_and_persistence_is_today():
    f = _frame(900)
    labels = pd.Series(np.resize(np.repeat(list(REGIMES), 40), len(f)), index=f.index)
    d = regime_dataset(f, labels, horizon=21)
    seen = []

    class Spy:
        classes_ = np.array(REGIMES)

        def fit(self, x, y):
            seen.append(len(x))
            return self

        def predict_proba(self, x):
            return np.full((len(x), 5), .2)

    pred = walk_forward(d, {'spy': Spy}, min_train=300)
    assert (pred.persistence == pred.regime).all()
    assert (pred.spy.dropna() == pred.regime[pred.spy.notna()]).all()  # ties -> today's regime
    assert seen and min(seen) >= 300


def test_holm_is_monotone_and_capped():
    out = holm({'a': .01, 'b': .02, 'c': .5})
    assert out == {'a': .03, 'b': .04, 'c': .5}
