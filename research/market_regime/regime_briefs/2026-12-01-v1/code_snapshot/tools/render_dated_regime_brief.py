"""Render a dated brief from frozen reconstructed evidence; reuse existing report helpers."""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import math
from pathlib import Path
import shutil

import pandas as pd

from research.market_regime.regime_brief import (
    AUTHOR, FOOTER, REGIME_NAMES, EMPIRICAL_SHARPE, RULE_INDEX,
    ddmmyyyy, table, heading, caption, grid, section_page, fits, chart_row, history_chart,
)
from research.market_regime.performance_report import accepted_window
from research.market_regime.run import ROOT, sha256
from research_reporting import SERIES, chart_style, register_fonts, style_identity
from research_library import resolve_component


def render(source, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    source, output = Path(source).resolve(), Path(output).resolve()
    current = json.loads((source/'summary.json').read_text())
    labels = pd.read_parquet(source/'labels.parquet')
    live = pd.read_csv(source/'freshness.csv').set_index('feature')
    if not labels.iloc[-1].valid or labels.index[-1] != pd.Timestamp(current['assessment_session']):
        raise ValueError('Invalid or mismatched dated evidence')
    output.mkdir(exist_ok=False, parents=True)
    fonts=ROOT/'assets/fonts'; register_fonts(fonts)
    component=resolve_component('yao_a4_report','1.0.0')
    day=pd.Timestamp(current['assessment_session']); date=ddmmyyyy(day)
    regime=REGIME_NAMES[current['regime']]; stress='under stress' if current['stressed'] else 'stress flag off'
    header=f"{AUTHOR}  |  {datetime.now(timezone.utc).strftime('%d/%m/%Y')}"
    report=component(font_directory=fonts,source='MacroDB: Yahoo and FRED',as_of=date,
                     title="Market regime brief | Yao's Secret",footer=FOOTER)
    report.canvas.setAuthor(AUTHOR)
    G,Gm,I,S=(current[k] for k in ['G','G_mean63','I','S'])
    z, raw=live['value'],live['raw']
    growth='above' if G>=Gm else 'below'
    inflation='high' if labels.iloc[-1].inflation_state=='high' else 'low'
    stress_names={'s_vix':'VIX','s_rates':'10-year yield volatility','s_oil':'Brent volatility','s_credit':'credit spread'}
    driver=max(stress_names,key=lambda k:z[k] if pd.notna(z[k]) else -math.inf)
    baseline=Path(current['baseline'])
    prior=json.loads((baseline/'live_snapshot/summary.json').read_text())
    change='unchanged from' if current['regime']==prior['regime'] else 'changed since'
    comparison=(f"The confirmed regime is {change} the 25/11/2026 brief. "
                f"G moved from {prior['G']:+.2f} to {G:+.2f}, I from {prior['I']:+.2f} to {I:+.2f}, "
                f"and S from {prior['S']:+.2f} to {S:+.2f}.")
    recent=labels.loc[day-pd.DateOffset(years=2):]
    year=labels.loc[day-pd.DateOffset(years=1):]
    source_note=f"Source: MacroDB (Yahoo/FRED), assessment {date}; retrieved 02/12/2026. Reconstructed, not a historical live call."
    figures=[]
    with chart_style(require_fonts=True):
        y=report.page(header,f'{regime}, {stress}')
        y=report.brief(y,(f"At the 1 December cutoff, the fixed model reads {regime.lower()}, with the "
                         f"stress flag {'on' if current['stressed'] else 'off'}. Growth is {growth} its "
                         f"63-observation trend and inflation pricing is {inflation}. The confirmed state began "
                         f"on {ddmmyyyy(current['persisted_state_start'])}."))
        y=heading(report,y,'What changed')
        y=report.paragraph(25,y,comparison,size=9.5,width=160,leading=1.4)+4
        y=table(report,y,[(25,'Factor','left',43),(72,'Reading','right',0),(82,'Fixed rule','left',103)],[
            ('Growth G',f'{G:+.2f}','Strong above +0.25; weak below -0.25; retain axis inside the band.'),
            ('Growth trend',f'{Gm:+.2f}','For weak growth / low inflation, G below its trend signals early recession; above signals late.'),
            ('Inflation I',f'{I:+.2f}','High above +0.25; low below -0.25; retain axis inside the band.'),
            ('Stress S',f'{S:+.2f}',f"Flag on above 2; off after five sessions at or below 2. Highest current gauge: {stress_names[driver]}."),
        ],size=9,gap=1.2)
        y=caption(report,y,f"Raw regime: {REGIME_NAMES[current['regime_raw']]}. Confirmed regime: {regime}. "
                  'A different raw regime needs five consecutive sessions before confirmation. '+source_note)
        y=heading(report,y,'How to read this call')
        y=grid(report,y,[
            ('A market state, not an official recession','Growth and inflation pricing define five states; stress is a separate overlay.','P1, P2'),
            ('Follow the fixed rules','The +/-0.25 axis buffer and five-session persistence reduce rapid reversals; no thresholds were refitted.','P3'),
            ('Market inputs lead the interpretation','Equities, cyclicals and copper/gold proxy growth; breakevens and oil proxy inflation.','G1, G10, G11, I1, I3'),
            ('Watch the components','A stress reading above 2 is a warning within the model, not a portfolio allocation instruction.','S1'),
        ])
        fits(y,1)

        y=section_page(report,header,'Inputs behind the 1 December assessment')
        defs=[('g_spx','S&P 500 vs 200-day average','pct'),('g_ixic','Nasdaq vs 200-day average','pct'),
              ('g_cycdef','Discretionary/staples vs 55-day','pct'),('g_cugold','Copper/gold vs 55-day','pct'),
              ('i_breakeven','5-year breakeven vs 200-day','pp'),('i_oil','Brent vs 200-day average','pct'),
              ('s_vix','VIX level','level'),('s_rates','10-year yield, 21-day volatility','bp'),
              ('s_oil','Brent, 21-day volatility','vol'),('s_credit','BAA minus 10-year Treasury','pp')]
        rows=[]
        for name,title,kind in defs:
            value=raw[name]
            text=(f'{100*(math.exp(value)-1):+.1f}%' if kind=='pct' else f'{100*value:.1f}%' if kind=='vol'
                  else f'{value:+.2f}pp' if kind=='pp' else f'{value:.1f}bp' if kind=='bp' else f'{value:.1f}')
            rows.append((title,ddmmyyyy(live.loc[name,'observation_date']),text,f'{z[name]:+.2f}'))
        y=table(report,y,[(25,'Input','left',83),(132,'Observed','right',0),(161,'Level','right',0),(185,'z','right',0)],rows,size=8.5,gap=.8)
        y=caption(report,y,'Observation dates differ because source lags are retained: Yahoo next ET midnight, '
                  'FRED next-session release floor, and Brent seven days. z is distance from its rolling mean in standard deviations. '+source_note)
        fig=chart_row((recent,[('G','G',SERIES[0],1.3),('G_mean63','63d avg',SERIES[1],1.0)],
                          'Growth and its trend',{'months':6,'band':.25}),
                      (recent,[('I','I',SERIES[0],1.3),('i_breakeven_clipped','Breakeven',SERIES[2],.9),('i_oil_clipped','Brent',SERIES[1],.9)],
                          'Inflation pricing',{'months':6,'band':.25}),height=39)
        figures.append(fig); y=report.chart(y,fig,height=39)
        fig=chart_row((year,[('S','S',SERIES[3],1.3),('s_vix','VIX',SERIES[0],.8),('s_credit','Credit',SERIES[2],.8)],
                          'Stress and its components',{'months':3,'threshold':2}),
                      (year,[('g_spx_clipped','S&P',SERIES[0],.9),('g_ixic_clipped','Nasdaq',SERIES[4],.9),
                             ('g_cycdef_clipped','XLY/XLP',SERIES[2],.9),('g_cugold_clipped','Cu/Au',SERIES[1],.9)],
                          'Growth contributors',{'months':3}),height=39)
        figures.append(fig); y=report.chart(y+3,fig,height=39)
        y=caption(report,y,'Top panels: 24 months. Bottom panels: 12 months. Axis units are z-scores. '
                  'Shading marks the +/-0.25 buffer; dashed line marks stress threshold 2. '+source_note)
        fits(y,2)

        y=section_page(report,header,'History, interpretation and limits')
        history=accepted_window(labels)
        fig=history_chart(labels);figures.append(fig);y=report.chart(y,fig,height=40)
        y=caption(report,y,f"Saved history extends through {date}; the accepted prefix through 25/11/2026 is unchanged. "
                  'Later sessions are reconstructed with the same detector and persistence rules. '+source_note)
        y=heading(report,y,'Willer and Saunders: historical context')
        y=table(report,y,[(25,'Sharpe by regime','left',65)]+[(x,h,'right',0) for x,h in [(104,'Goldil.'),(125,'Overh.'),(145,'Stagf.'),(165,'Early r.'),(185,'Late r.')]],
                [(name,*(f'{v:+.2f}' for v in values)) for name,values in EMPIRICAL_SHARPE],size=8.5,gap=.8)
        y=caption(report,y,'Source: Willer and Saunders, chart estimates reproduced from the prior brief, monthly since the early 1970s (about +/-0.1). '
                  'These are their historical findings, not newly calculated ETF returns or forecasts.')
        y=heading(report,y,'Limits of the dated update')
        y=report.paragraph(25,y,'This assessment was rebuilt on 2 December for the 1 December cutoff. '
                  'Newly retrieved and potentially revised histories are not proof of what was recorded live on that date. '
                  'Conservative source clocks and missing-data rules remain in force; no estimates were substituted. '
                  'Yahoo prices can be split-restated, and continuous futures can contain roll gaps. '
                  'The model uses market proxies; its recession labels are not official economic recession dates. '
                  'ETF performance and allocation recommendations are outside this brief.',size=9,width=160,leading=1.4)+4
        y=heading(report,y,'Next assessment')
        y=report.paragraph(25,y,f"Watch G versus {Gm:+.2f}, both axes versus +/-0.25, and S versus 2. "
                  'Confirmation depends on the full persistence rule, not a single threshold crossing. '
                  'This report is a dated research update awaiting human research review.',size=9,width=160,leading=1.4)
        fits(y,3)
    report.save(output/'regime-brief.pdf')
    for fig in figures: plt.close(fig)
    ledger={'summary':current,'features':live.reset_index().to_dict('records'),'input_table':rows,
            'comparison_baseline':prior,'empirical_sharpe':EMPIRICAL_SHARPE}
    (output/'displayed-evidence.json').write_text(json.dumps(ledger,indent=2,default=str)+'\n')
    files=[Path(__file__).resolve(),ROOT/'tools/update_regime_brief_evidence.py',ROOT/'research/market_regime/regime_brief.py',
           ROOT/'research/market_regime/monthly_delivery.py',ROOT/'research/market_regime/data.py',ROOT/'research/market_regime/marketregime.py',
           ROOT/'research/market_regime/spec.py',ROOT/'src/research_reporting/pdf.py',ROOT/'src/research_reporting/__init__.py',ROOT/'yao-secret-theme.md']
    for path in files:
        dest=output/'code_snapshot'/path.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,dest)
    manifest={'schema_version':1,'study_id':'market_regime','report':'regime_brief','version':output.name,
              'status':'candidate_dated_update_pending_human_research_review','live_trading_approved':False,
              'assessment_cutoff':current['assessment_cutoff'],'retrieved_at':current['retrieved_at'],
              'historical_live_or_pit_claim':False,'detector_methodology_changed':False,
              'source':str(source.relative_to(ROOT)),'component':component.provenance(),
              'reporting':{**style_identity(ROOT/'yao-secret-theme.md'),'pages':report.pages},
              'dependencies':{k:importlib.metadata.version(k) for k in ['pandas','numpy','matplotlib','reportlab','PyMuPDF','exchange-calendars']},
              'source_artifacts':{str(p.relative_to(source)):sha256(p) for p in source.iterdir() if p.is_file()},
              'reproduction_command':f"PYTHONPATH=src:. .venv-monthly/bin/python tools/render_dated_regime_brief.py --source {source.relative_to(ROOT)} --out <new-output-directory>",
              'review':{'status':'pending_human_research_review'}}
    manifest['artifacts']={str(p.relative_to(output)):sha256(p) for p in output.rglob('*') if p.is_file()}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2,default=str)+'\n')
    print(json.dumps({'pdf':str(output/'regime-brief.pdf'),'pages':report.pages}))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();render(args.source,args.out)
