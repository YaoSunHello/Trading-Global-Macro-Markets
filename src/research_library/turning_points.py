"""Retrospective price diagnostics; never use pivots as contemporaneous inputs."""
import numpy as np
import pandas as pd


def retrospective_turning_points(levels,reversal=.10):
    """Alternating extrema confirmed only after the specified opposite move.

    Outputs both hindsight pivot dates and later confirmation dates. Final
    unconfirmed extrema are absent. A positive reversal is measured from the
    running low; a negative reversal from the running high (asymmetric bases).
    """
    if not 0<reversal<1 or not levels.index.is_monotonic_increasing or levels.index.has_duplicates:
        raise ValueError('Need ordered unique dates and a reversal fraction in (0,1)')
    if len(levels)<2 or not np.isfinite(levels).all() or (levels<=0).any():
        raise ValueError('Need positive complete observed levels')
    high=low=float(levels.iloc[0]); high_day=low_day=levels.index[0]
    direction=0; rows=[]
    for day,value in levels.iloc[1:].items():
        value=float(value)
        if direction>=0:
            if value>high:high,high_day=value,day
            if value<=high*(1-reversal):
                rows.append(dict(kind='peak',pivot_date=high_day,confirmation_date=day,level=high))
                direction=-1;low,low_day=value,day;continue
        if direction<=0:
            if value<low:low,low_day=value,day
            if value>=low*(1+reversal):
                rows.append(dict(kind='trough',pivot_date=low_day,confirmation_date=day,level=low))
                direction=1;high,high_day=value,day
    return pd.DataFrame(rows,columns=['kind','pivot_date','confirmation_date','level'])
