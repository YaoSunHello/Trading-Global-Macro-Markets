"""Compare an engineer-exported timeline segment table with the researcher reference tables.
Usage: python3 validate_timeline.py regime_segments.csv stress_segments.csv
Each CSV needs columns: start,end,label (ISO dates, inclusive). Exit code 1 on any mismatch."""
import sys, pandas as pd
here = __file__.rsplit('/', 1)[0] + '/'
def load(p):
    d = pd.read_csv(p, parse_dates=['start', 'end'])
    return d[['start', 'end', 'label']].reset_index(drop=True)
def cmp(name, got, ref):
    ok = True
    if len(got) != len(ref):
        print(f'{name}: segment count {len(got)} != reference {len(ref)}'); ok = False
    m = min(len(got), len(ref))
    bad = (got.iloc[:m] != ref.iloc[:m]).any(axis=1)
    for i in bad[bad].index[:10]:
        print(f'{name}: row {i} got {got.iloc[i].tolist()} ref {ref.iloc[i].tolist()}'); ok = False
    print(f'{name}: {"PASS" if ok else "FAIL"} ({len(got)} vs {len(ref)})'); return ok
if __name__ == '__main__':
    r = cmp('regime', load(sys.argv[1]), load(here + 'reference_regime_episodes.csv'))
    s = cmp('stress', load(sys.argv[2]), load(here + 'reference_stress_episodes.csv'))
    sys.exit(0 if r and s else 1)
