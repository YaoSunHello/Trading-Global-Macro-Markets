"""Training-only empirical state distributions for future risk direction."""
import numpy as np

LABELS=np.array(['decrease','stable','increase'])


def risk_direction_labels(current_variances, future_variances, lower=.8, upper=1.2):
    """Relative-volatility bands; valid variances only, no time alignment here."""
    current,future=np.broadcast_arrays(np.asarray(current_variances,float),np.asarray(future_variances,float))
    if not 0<lower<1<upper or not np.isfinite(current).all() or not np.isfinite(future).all() or (current<=0).any() or (future<0).any():
        raise ValueError('Need positive current and nonnegative future variances and valid bands')
    ratio=np.sqrt(future/current)
    return np.where(ratio<lower,'decrease',np.where(ratio>upper,'increase','stable'))


def state_direction_probabilities(train_probabilities, future_variances,
        test_probabilities, current_variances, shrinkage=21, lower=.8, upper=1.2):
    """Return P(decrease,stable,increase), conditional on today's variance.

    Caller must restrict training to complete future windows already available
    before the refit. State-weighted empirical future-variance distributions are
    shrunk by 21 unconditional training observations. No test outcomes enter.
    State IDs are arbitrary; simultaneous column permutation is invariant.
    """
    q=np.asarray(train_probabilities,float);qt=np.asarray(test_probabilities,float)
    y=np.asarray(future_variances,float);v=np.asarray(current_variances,float)
    if q.ndim!=2 or qt.ndim!=2 or q.shape[1]!=qt.shape[1] or y.shape!=(len(q),) or v.shape!=(len(qt),) or not len(y) or shrinkage<=0:
        raise ValueError('Inconsistent state/training/forecast dimensions')
    if not np.isfinite(q).all() or not np.isfinite(qt).all() or (q<0).any() or (qt<0).any() or not np.allclose(q.sum(1),1) or not np.allclose(qt.sum(1),1):
        raise ValueError('Invalid filtered probabilities')
    labels=risk_direction_labels(v[:,None],y[None,:],lower=lower,upper=upper)
    weights=q.sum(0)
    out=[]
    for name in LABELS:
        flags=(labels==name).astype(float)
        conditional=(flags@q+shrinkage*flags.mean(1)[:,None])/(weights+shrinkage)
        out.append(np.sum(qt*conditional,axis=1))
    result=np.column_stack(out)
    if not np.allclose(result.sum(1),1):raise FloatingPointError('Direction probabilities must sum to one')
    return result
