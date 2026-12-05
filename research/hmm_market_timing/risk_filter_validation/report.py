"""Presentation of a completed frozen experiment; no fitting or result editing."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from research_reporting import register_fonts,chart_style,export_chart,SERIES
from research.hmm_market_timing.run import ROOT,sha


def render(path):
    run=Path(path)
    manifest=json.loads((run/'artifact_hashes.json').read_text())
    assert all(sha(run/name)==value for name,value in manifest.items())
    dest=run/'presentation';dest.mkdir(exist_ok=False)
    register_fonts(ROOT/'assets/fonts')
    scores=pd.read_csv(run/'paired_scores.csv')
    f=scores[scores.horizon.eq(21)&scores.block.eq(63)]
    calibration=pd.read_csv(run/'calibration_bins.csv')
    warning=pd.read_csv(run/'warning_summary.csv')
    pred=pd.read_parquet(run/'predictions.parquet')
    ref=pred[pred.variant.eq('reference')&pred.horizon.eq(21)].set_index('date').sort_index()
    asof=str(pd.to_datetime(ref.target_end).max().date())
    source='Frozen Yahoo/FRED inputs; causal HMM; exploratory historical risk forecasts'
    with chart_style(require_fonts=True):
        fig,axes=plt.subplots(1,2,figsize=(11,4.8))
        for ax,loss in zip(axes,['qlike','brier']):
            a=f[f.loss.eq(loss)]
            for i,r in enumerate(a.itertuples()):
                ax.errorbar(r.difference,i,xerr=[[r.difference-r.low_adjusted],[r.high_adjusted-r.difference]],fmt='o',capsize=3,color=SERIES[0])
            ax.axvline(0,color='#5B6B7D',ls='--',lw=.8)
            ax.set(yticks=np.arange(len(a)),yticklabels=a.variant.tolist(),xlabel='HMM minus matched all-input baseline',title=loss.upper()+' · one month')
        fig.suptitle('Risk forecast differences · adjusted paired-block intervals')
        export_chart(fig,dest/'paired_risk_losses.png',source=source,as_of=asof);plt.close(fig)
        fig,axes=plt.subplots(1,2,figsize=(11,4.8))
        for method,color in [('baseline',SERIES[0]),('hmm',SERIES[1])]:
            a=calibration[calibration.variant.eq('reference')&calibration.horizon.eq(21)&calibration.method.eq(method)]
            axes[0].plot(a.forecast,a.event_rate,'o-',label=method,color=color)
            a=warning[warning.method.eq(method)&warning.confirmations.eq(3)]
            axes[1].plot(a.unmatched_per_year,a.recall,'o-',label=method,color=color)
        axes[0].plot([0,1],[0,1],'--',color='#5B6B7D',lw=.8)
        axes[0].set(xlabel='Forecast high-volatility probability',ylabel='Observed frequency',title='One-month event calibration',xlim=(0,1),ylim=(0,1))
        axes[1].set(xlabel='Unmatched alarms per year',ylabel='Event recall',title='Warning trade-off · five fixed thresholds',ylim=(0,1.05))
        for ax in axes:ax.legend()
        export_chart(fig,dest/'calibration_and_warnings.png',source=source,as_of=asof);plt.close(fig)
        fig,axes=plt.subplots(2,1,figsize=(11,7))
        for ax,(start,end,title) in zip(axes,[('2019-12-01','2020-12-31','2020'),('2021-10-01','2023-03-31','2022 drawdown and recovery')]):
            a=ref.loc[start:end]
            ax.plot(a.index,np.sqrt(a.actual_variance)*100,label='Subsequent one-month realized volatility',color=SERIES[2],alpha=.8)
            for method,color in [('baseline',SERIES[0]),('hmm',SERIES[1])]:ax.plot(a.index,np.sqrt(a[f'{method}_variance'])*100,label=method+' forecast',color=color)
            ax.set(title=title,ylabel='Annualized volatility (%)');ax.legend(fontsize=8)
        export_chart(fig,dest/'risk_episodes.png',source=source+'; future outcomes shown for evaluation only',as_of=asof);plt.close(fig)
    json_file=dict(source_manifest_sha256=sha(run/'artifact_hashes.json'),renderer_sha256=sha(Path(__file__)),artifacts={p.name:sha(p) for p in dest.iterdir() if p.is_file()})
    (dest/'manifest.json').write_text(json.dumps(json_file,indent=2)+'\n')
    return dest


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    run=sorted((root/'experiments').glob('*/artifact_hashes.json'))[-1].parent
    print(render(run))
