"""One-page CiCi's Secret conclusion from retained research evidence only."""
from datetime import datetime,timezone
import json
from pathlib import Path
import shutil

import pandas as pd
import pymupdf

from research_library import resolve_component
from research_reporting import COLORS,BRAND_EN
from research_reporting.pdf import FACES
from research.hmm_market_timing.run import ROOT,STUDY,sha

V2=STUDY/'v2_experiments/20261204T120144593139Z'
DIAGNOSTIC=STUDY/'diagnostic_experiments/20261204T122807124365Z'
HORIZON=STUDY/'horizon_experiments/20261204T112019769699Z'


def generate():
    inputs=[V2/'metrics.csv',DIAGNOSTIC/'paired_ratio_tests.csv',DIAGNOSTIC/'study_receipt.json',HORIZON/'summary_common.csv']
    for p in inputs:
        manifest=json.loads((p.parent/'artifact_hashes.json').read_text())
        if sha(p)!=manifest[p.name]:raise RuntimeError('Changed evidence: '+str(p))
    out=STUDY/'conclusions'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    out.mkdir(parents=True,exist_ok=False)
    component=resolve_component('cici_a4_report','1.0.0')
    report=component(font_directory=ROOT/'assets/fonts',source='Yahoo Finance / FRED; retained research runs',
        as_of='24 Nov 2026',title='HMM regime allocation — research conclusion',
        footer='Personal views, not investment advice. Sources: Yahoo Finance / FRED; retained research runs. Portfolio data to 24 Nov 2026.')
    y=report.page("CiCi's Secret  /  Quant research",'HMM regime allocation')
    report.text(185,24,'04 DEC 2026',size=8.5,color='slate',align='right')
    report.line(49,color='sand')
    brief='Better regime probabilities did not translate into a demonstrated incremental portfolio edge.'
    by=53
    lines=report.wrap(brief,150,size=10.5,role='strong')
    bh=9+len(lines)*10.5*1.35/report.unit
    report.canvas.setFillColor(COLORS['sky-wash'])
    report.canvas.rect(25*report.unit,(297-by-bh)*report.unit,160*report.unit,bh*report.unit,stroke=0,fill=1)
    report.paragraph(30,by+4,brief,width=150,size=10.5,role='strong',leading=1.35)
    y=by+bh+5
    report.text(25,y,'Method & construction',size=15,role='heading');y+=8
    paragraphs=[
        'We labeled history with five rule-based growth, inflation and stress regimes, then fitted a five-state diagonal Gaussian HMM to ten daily Yahoo/FRED features. Walk-forward estimation began with 1,260 complete observations and refitted quarterly. Scaling, economic-label mapping and asset selection used training data only; inference used causal filtering.',
        'Forecast horizons spanned one day to six months. One-month probabilities reduced Brier loss by 21% versus persistence and 12% versus training frequencies, but did not pass the stricter joint evidence threshold.',
        'Allocation blended five training-only, equal-weight top-three ETF sleeves using forecast probabilities, alongside a 50% SPY core. Monthly reviews, a 4pp trading band, lagged fills, 10bp friction and a 10% estimated volatility cap were fixed before results.'
    ]
    for text in paragraphs:
        y=report.paragraph(25,y,text,width=120,size=10.5,leading=1.35)+2
    # Narrow notes preserve the theme's readable main column.
    for sy,label,text in [
        (by+bh+15,'SAMPLE','13 Apr 2016 to\n24 Nov 2026\n2,668 valuations'),
        (by+bh+43,'OBJECTIVE','Lower drawdown;\nsteadier growth.'),
        (by+bh+64,'STATUS','Exploratory.\nFX omitted.\nNo live signal.')]:
        report.text(155,sy,label,size=8,role='label',color='slate',tracking=.5)
        report.paragraph(155,sy+5,text,width=30,size=8.5,color='slate',leading=1.35)
    y+=1
    report.text(25,y,'Portfolio evidence',size=15,role='heading');y+=8
    report.text(25,y,'STRATEGY',size=8.5,role='label',tracking=.5)
    for right,label in [(136,'CAGR'),(162,'MAX DD'),(185,'SHARPE')]:
        report.text(right,y,label,size=8.5,role='label',align='right',tracking=.3)
    report.line(y+4,color='ink');y+=6
    metrics=pd.read_csv(V2/'metrics.csv');metrics=metrics[metrics.cost_fraction.eq(.001)].set_index('strategy')
    displayed=[]
    for key,label in [('hmm_1m','HMM blend + core + cap'),('rule_top3','Current-regime top three'),
                       ('spy_buy_hold','SPY buy-and-hold'),('spy_vol_cap','SPY + volatility cap')]:
        row=metrics.loc[key]
        report.text(25,y,label,size=9.5)
        for right,value in [(136,f'{row.cagr:.1%}'),(162,f'{row.maximum_drawdown:.1%}'),(185,f'{row.sharpe:.3f}')]:report.number(right,y,value)
        displayed.append(dict(strategy=key,cagr=float(row.cagr),maximum_drawdown=float(row.maximum_drawdown),sharpe=float(row.sharpe)))
        report.line(y+4.8);y+=6.3
    y+=3
    report.text(25,y,'Inference',size=15,role='heading');y+=8
    evidence=('The blend reduced SPY drawdown, but sacrificed growth without reducing time below its prior peak. Capped SPY achieved higher growth and lower drawdown. Against otherwise identical fixed historical probabilities, HMM Sharpe (0.642 vs 0.670) and Sortino (0.874 vs 0.912) showed no significant improvement in 6,000 paired block draws. A 172-refit state/window sensitivity grid found no reliable positive edge. Late risk-on shifts were consistent with missed rebounds, not proof of causality.')
    y=report.paragraph(25,y,evidence,width=160,size=10.5,leading=1.35)
    y+=4
    limits=('Scope: 35 verified ETFs; native-currency adjusted-return approximation, with FX omitted. Retrospective universe/horizon selection, restated prices and asynchronous execution limit inference. No independent confirmation or actual base-currency unhedged-account claim is established.')
    y=report.paragraph(25,y,limits,width=160,size=8.5,color='slate',leading=1.25)
    if y>262:raise RuntimeError(f'Content reaches footer: y={y:.2f}mm; shorten prose, do not shrink fonts')
    pdf=out/'cici-secret-hmm-research-conclusion.pdf';report.save(pdf)
    doc=pymupdf.open(pdf)
    if len(doc)!=1:raise RuntimeError('Conclusion must remain one page')
    assert doc.metadata['author']==BRAND_EN
    page=doc[0]
    text=page.get_text()
    assert all(t in text for t in ['HMM regime allocation','0.642','0.670','172','FX omitted'])
    fonts=[]
    for font in page.get_fonts(full=True):
        blob=doc.extract_font(font[0])[-1]
        if not blob:raise RuntimeError('Font is not embedded: '+str(font))
        fonts.append(font[3])
    page.get_pixmap(matrix=pymupdf.Matrix(1.7,1.7),alpha=False).save(out/'preview.png')
    doc.close()
    source_files=[Path(__file__),ROOT/'yao-secret-theme.md',ROOT/'src/research_reporting/__init__.py',ROOT/'src/research_reporting/pdf.py',ROOT/'research/components.yaml']
    for p in source_files:
        dest=out/'source'/p.relative_to(ROOT);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest)
    manifest=dict(status='presentation_only_exploratory_not_approved_research',new_data_collection=False,methodology_changed=False,
        brand=BRAND_EN,brand_zh='七七的秘密',theme_spec=sha(ROOT/'yao-secret-theme.md'),component=component.provenance(),pages=1,
        inputs={str(p.relative_to(ROOT)):sha(p) for p in inputs},displayed_metrics=displayed,embedded_fonts=fonts,
        pdf_sha256=sha(pdf),preview_sha256=sha(out/'preview.png'),body_end_mm=y,
        layout_note='Compact one-page conclusion; body retains Inter 10.5pt with 1.35 leading and 120mm main column, full-width inference/table.',
        chinese_font_exception='English report uses English brand; Chinese alias is recorded in theme metadata. No CJK page text or substitute glyphs.')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({'pdf':str(pdf),'preview':str(out/'preview.png'),'body_end_mm':y,'fonts':fonts},indent=2))
    return pdf


if __name__=='__main__':generate()
