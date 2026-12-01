"""Render the retained synthetic demonstration; run from the workspace root."""
from pathlib import Path
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.colors import HexColor, white
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
root=Path('research/market_regime/performance_runs/20261125T202014Z-5f887a9b')
x=pd.read_csv(root/'metrics.csv');x=x[(x.execution_lag==0)&(x.variant=='base')&(x['sample']=='own_life')]
W,H=landscape(A4);out=Path('output/pdf/Performance-Demonstration-Readable.pdf');c=canvas.Canvas(str(out),pagesize=(W,H));c.setTitle('Performance demonstration - rendered reader')
regs=['GOLDILOCKS','OVERHEATING','STAGFLATION','EARLY_RECESSION','LATE_RECESSION'];labs=['Goldilocks','Overheating','Stagflation','Early recession','Late recession'];names={'SYNTH_US':'USD fund (simulated)','SYNTH_GBP':'GBP fund (simulated)','SYNTH_ER':'Futures index (simulated)'}
def text(t,y,size=11,bold=False,color='#334155',width=None,left=36):
 p=Paragraph(t,ParagraphStyle('p',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.4,textColor=HexColor(color)));w,h=p.wrap(width or W-72,H);p.drawOn(c,left,y-h);return y-h

def page(n,title,sub):
 c.setFillColor(white);c.rect(0,0,W,H,fill=1,stroke=0)
 text('DEMONSTRATION / SIMULATED DATA ONLY',H-20,9,True,'#a16207')
 text(title,H-48,23,True,'#0f172a');text(sub,H-89,11)
 text('Source: synthetic run 20261125T202014Z-5f887a9b. Zero real instruments analysed.',26,8)
 c.setFont('Helvetica',8);c.drawRightString(W-36,15,f'Page {n} of 4')

def pct(v):return 'n/a' if pd.isna(v) else f'{100*v:.1f}%'
def matrix(group,overlay,y):
 a=x[(x.comparison_group==group)&(x.overlay==overlay)];left=36;labelw=145;cw=(W-72-labelw)/5;rh=70
 c.setFillColor(HexColor('#eef2f6'));c.rect(left,y-30,W-72,30,fill=1,stroke=0)
 for j,l in enumerate(['Instrument']+labs):text(l,y-8,10,True,width=labelw-10 if j==0 else cw-10,left=left+6 if j==0 else left+labelw+(j-1)*cw+6)
 y-=30
 for key,g in a.groupby('instrument_id',sort=False):
  text(names.get(key,key),y-18,10,True,width=labelw-12)
  for j,reg in enumerate(regs):
   q=g[g.regime==reg]
   if q.empty:continue
   r=q.iloc[0];ok=bool(r.sufficient) and bool(r.risk_adjusted_eligible);val=f'{r.sharpe:.2f}' if ok and pd.notna(r.sharpe) else 'Too few days'
   leftcell=left+labelw+j*cw;c.setFillColor(HexColor('#e5e7eb' if not ok else '#e0f2ed' if r.sharpe>=0 else '#fae2e5'));c.rect(leftcell+1,y-rh+1,cw-2,rh-2,fill=1,stroke=0)
   text(val,y-8,16 if ok else 10,True,'#0f172a',cw-12,leftcell+7);text('Vol: '+pct(r.annualized_volatility),y-34,9,width=cw-12,left=leftcell+7);text(f'{int(r.n_unique_label_sessions)} days / {int(r.n_episodes)} episodes',y-49,8,width=cw-12,left=leftcell+7)
  y-=rh
 return y
page(1,'Performance report: format preview','These generated numbers demonstrate the report layout. They are not measured ETF returns and do not support investment conclusions.')
text('Fund returns - all days',H-137,15,True);y=matrix('funded_total_return','all',H-164)
y=text('How to read this table',y-23,14,True);y=text('Large numbers are Sharpe ratios. Green is positive; red is negative. Vol is annualised excess-return volatility. Grey cells fail the minimum of 250 distinct label days and 3 episodes.',y-8)
y=text('Each row uses that simulated fund\'s own available history. Columns describe market-implied regimes, not official recessions or CPI levels.',y-10)
text('Research status: regime labels accepted with limitations. Final ETF selections, index data and mixed-market methodology remain outstanding.',y-12)
c.showPage()
page(2,'Fund returns: stressed and calm days','The same two simulated funds, split by the stress overlay. A grey cell means insufficient evidence, not zero performance.')
text('Stressed days',H-137,14,True);y=matrix('funded_total_return','stressed',H-160);text('Calm days',y-18,14,True);matrix('funded_total_return','calm',y-43)
c.showPage()
page(3,'Futures index: separate comparison','SIMULATED DATA. Futures excess returns exclude collateral interest. This comparison is kept separate from funded ETF total returns.')
y=H-137
for ov,heading in [('all','All days'),('stressed','Stressed days'),('calm','Calm days')]:
 text(heading,y,13,True);y=matrix('futures_excess_return',ov,y-24)-17
c.showPage()
page(4,'Price index and research notes','SIMULATED DATA. Price changes exclude cash interest and carry, so no funded-return Sharpe ratio is shown.')
y=H-135;lefts=[36,194,352,510,668];heads=['Regime','Median daily change','5th percentile','95th percentile','Annualised volatility'];c.setFillColor(HexColor('#eef2f6'));c.rect(36,y-30,W-72,30,fill=1,stroke=0)
for l,h in zip(lefts,heads):text(h,y-7,9,True,width=145,left=l+4)
y-=30;a=x[(x.comparison_group=='price_only')&(x.overlay=='all')]
for reg,lab in zip(regs,labs):
 r=a[a.regime==reg].iloc[0]
 for l,v in zip(lefts,[lab,pct(r.q50_raw),pct(r.q05_raw),pct(r.q95_raw),pct(r.raw_annualized_volatility)]):text(v,y-9,10,width=145,left=l+4)
 y-=32
text('What the final empirical report must disclose',y-16,14,True);y-=43
for t in ['Actual regime-label coverage is April 2011-November 2026. The 2008 financial crisis is qualitative context only.','Historical market inputs are reconstructed, not fully point-in-time reliable. Missing days split episodes; separate episodes are never joined into one drawdown curve.','The sealed run also contains confidence intervals, Sortino, benchmark alpha where clocks match, episode drawdowns, coverage and additional chart variants.','This reader export displays existing synthetic metrics only. Original research data and the sealed run are unchanged.']:
 y=text(t,y,10)-9
c.save();print(out.resolve())
