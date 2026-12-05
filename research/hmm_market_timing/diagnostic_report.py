"""Presentation-only views of a completed diagnostic run; does not fit or trade."""
from pathlib import Path
import json
import pandas as pd
import matplotlib.pyplot as plt
from research_reporting import register_fonts,chart_style,export_chart,SERIES
from research.hmm_market_timing.run import ROOT,STUDY,sha
from research.hmm_market_timing.diagnostics import HORIZON,V2


def render(run,version='presentation-v2'):
    run=Path(run)
    manifest=json.loads((run/'artifact_hashes.json').read_text())
    assert all(sha(run/name)==digest for name,digest in manifest.items())
    dest=run/version;dest.mkdir(exist_ok=False)
    register_fonts(ROOT/'assets/fonts')
    table=pd.read_csv(run/'paired_ratio_tests.csv')
    table=table[table.overlay.eq('cap')&table.baseline.eq('static_initial')&table.block_length.eq(63)]
    names={'reference_5state_expanding':'5 states · expanding','3y_2states':'2 states · 3 years',
           '3y_3states':'3 states · 3 years','10y_2states':'2 states · 10 years','10y_3states':'3 states · 10 years'}
    with chart_style(require_fonts=True):
        fig,axes=plt.subplots(1,2,figsize=(11,5))
        for ax,metric in zip(axes,['sharpe','sortino']):
            f=table[table.metric.eq(metric)].set_index('variant').loc[list(names)]
            y=list(range(len(f)))
            ax.errorbar(f.difference,y,xerr=[f.difference-f.lower95,f.upper95-f.difference],fmt='o',capsize=3,color=SERIES[0])
            ax.axvline(0,color='#5B6B7D',linestyle='--',linewidth=.8)
            ax.set_yticks(y,[names[x] for x in f.index]);ax.invert_yaxis()
            ax.set(title=metric.title()+' difference',xlabel='HMM minus fixed frequencies · 95% paired-block interval')
        export_chart(fig,dest/'paired_ratio_comparison.png',source='Frozen native-currency v2 returns; 6000 paired block draws; not an alpha test',as_of='2026-11-24')
        plt.close(fig)
    forecast=pd.read_parquet(HORIZON/'forecasts.parquet')
    forecast=forecast[forecast.horizon.eq(21)].set_index('date')
    probability=forecast[['p_STAGFLATION','p_EARLY_RECESSION','p_LATE_RECESSION']].sum(axis=1)
    prices=pd.read_parquet(V2/'prices.parquet').SPY
    pivots=pd.read_csv(run/'price_pivots.csv',parse_dates=['pivot_date'])
    pivots=pivots[pivots.threshold.eq(.1)]
    with chart_style(require_fonts=True):
        fig,axes=plt.subplots(2,1,figsize=(11,8))
        for ax,(start,end,title) in zip(axes,[('2019-12-01','2020-12-31','2020 crash and recovery'),('2021-10-01','2023-03-31','2022 drawdown and recovery')]):
            p=prices.loc[start:end];q=probability.loc[start:end]
            ax.plot(p.index,100*p/p.iloc[0],color=SERIES[0],label='SPY adjusted level · start = 100')
            ax.set(title=title,ylabel='SPY normalized level')
            right=ax.twinx();right.plot(q.index,q,color=SERIES[1],label='Combined defensive-label probability')
            right.axhline(.5,color='#5B6B7D',linestyle='--',linewidth=.8);right.set(ylim=(0,1),ylabel='Probability')
            turns=pivots[pivots.pivot_date.between(pd.Timestamp(start),pd.Timestamp(end))]
            for pivot in turns.itertuples():
                ax.axvline(pivot.pivot_date,color='#C9A97A',linewidth=.7,alpha=.8)
                ax.annotate(pivot.kind,(pivot.pivot_date,100*prices.loc[pivot.pivot_date]/p.iloc[0]),
                            xytext=(3,-13 if pivot.kind=='peak' else 7),textcoords='offset points',fontsize=8)
            ax.legend(loc='upper left',fontsize=8);right.legend(loc='lower right',fontsize=8)
        export_chart(fig,dest/'transition_timing.png',source='Frozen Yahoo/FRED history; 10% reversal pivots are hindsight diagnostics, not trading inputs',as_of='2026-11-24')
        plt.close(fig)
    receipt={'source_artifact_manifest_sha256':sha(run/'artifact_hashes.json'),
        'renderer_sha256':sha(Path(__file__)),
        'artifacts':{p.name:sha(p) for p in dest.iterdir() if p.is_file()}}
    (dest/'manifest.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return dest


if __name__=='__main__':
    run=sorted((STUDY/'diagnostic_experiments').glob('*/artifact_hashes.json'))[-1].parent
    print(render(run))
