"""Next-regime classification against persistence ("the regime stays as today").

Labels are an existing rule-based regime series; this module never recomputes them.
Row t = a forecast made after the close of session t. Today's regime is the label
decided at the open of t. Target = the label 21 sessions later.
"""
import numpy as np
import pandas as pd

REGIMES = ('GOLDILOCKS', 'OVERHEATING', 'STAGFLATION', 'EARLY_RECESSION', 'LATE_RECESSION')
FEATURES = ('g_spx', 'g_ixic', 'g_cycdef', 'g_cugold', 'i_breakeven', 'i_oil',
            's_vix', 's_rates', 's_oil', 's_credit')


def regime_dataset(features, labels, horizon=21):
    """Rows indexed by session t with inputs, today's regime, its age and the regime `horizon` sessions later.

    features: DataFrame on the session calendar. labels: Series of regime names on the same
    calendar (missing or 'UNDEFINED' = unavailable). Age counts sessions since the last change,
    computed from labels up to t only; it restarts after any unavailable gap.
    """
    calendar = features.index
    today = labels.reindex(calendar).where(lambda s: s.isin(REGIMES))
    run = (today.ne(today.shift()) | today.isna()).cumsum()
    age = today.groupby(run).cumcount() + 1
    out = features[list(FEATURES)].copy()
    out['regime'] = today
    out['age'] = age.where(today.notna())
    out['target'] = today.shift(-horizon)
    out['target_position'] = np.arange(len(out)) + horizon
    return out


def design_matrix(rows):
    """Ten features, one-hot today's regime (fixed order), regime age."""
    x = rows[list(FEATURES)].copy()
    for name in REGIMES:
        x['now_' + name] = (rows.regime == name).astype(float)
    x['age'] = rows.age.astype(float)
    return x


def walk_forward(rows, models, *, min_train=750, horizon=21):
    """Quarterly refit; each fit sees only rows whose target was known before the refit session.

    models: {name: factory returning a fresh scikit-learn style classifier}.
    Returns a DataFrame with one predicted regime column per model plus 'persistence'.
    Ties go to today's regime.
    """
    complete = rows.dropna(subset=list(FEATURES) + ['regime', 'age', 'target'])
    x = design_matrix(rows)
    position = pd.Series(np.arange(len(rows)), index=rows.index)
    quarter = rows.index.to_period('Q')
    starts = [i for i in range(len(rows)) if i == 0 or quarter[i] != quarter[i - 1]]
    pred = pd.DataFrame(index=complete.index, columns=['persistence', *models], dtype=object)
    pred['persistence'] = complete.regime
    for k, start in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(rows)
        train = complete[position[complete.index] + horizon < start]
        test = complete[(position[complete.index] >= start) & (position[complete.index] < end)]
        if len(train) < min_train or test.empty:
            continue
        for name, make in models.items():
            mu, sd = x.loc[train.index].mean(), x.loc[train.index].std().replace(0, 1)
            model = make()
            model.fit((x.loc[train.index] - mu) / sd, train.target)
            p = model.predict_proba((x.loc[test.index] - mu) / sd)
            full = pd.DataFrame(0.0, index=test.index, columns=list(REGIMES))
            full[list(model.classes_)] = p
            top = full.max(axis=1)
            tied = full.eq(top, axis=0)
            today_tied = pd.Series([tied.at[i, r] for i, r in zip(test.index, test.regime)], index=test.index)
            pred.loc[test.index, name] = np.where(today_tied, test.regime, full.idxmax(axis=1))
    return pred.assign(target=complete.target, regime=complete.regime)


def holm(p_values):
    """Holm-adjusted p-values for a dict {name: p}."""
    names = sorted(p_values, key=p_values.get)
    m, running, out = len(names), 0.0, {}
    for i, name in enumerate(names):
        running = max(running, min(1.0, (m - i) * p_values[name]))
        out[name] = running
    return out
