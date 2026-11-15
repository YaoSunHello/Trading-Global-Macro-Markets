# Systematic Trading — Appendix A source integration

Source: `Systematic Trading.epub`, `OEBPS/Autopilot_ebook-29.xhtml`, “Sources of free data”.
Audit and live checks: 15 November 2026. The book lists providers, not a fixed universe of series;
the initial mappings below are explicit starter datasets rather than every dataset a provider offers.

| Book URL | Result | Remaining requirement |
|---|---|---|
| www.quandl.com | Now Nasdaq Data Link. Live unauthenticated FRED/GDP test returned HTTP 403 HTML. No adapter or dataset enabled. | Working API access and selected dataset entitlements; not all datasets are free. Existing FRED adapter already supplies US macro data. |
| finance.yahoo.com | Existing Yahoo adapter and instrument mappings retained; disabled by default. | Explicit provider selection for personal research; unofficial endpoint and adjusted history limitations still apply. No fresh Yahoo live test in this audit. |
| www.bloomberg.com/markets/chart/data/1D/AAPL:US | Exact historical endpoint returned HTTP 403. No adapter enabled. | A supported data interface and appropriate access; old chart URL cannot currently be imported. |
| www.eoddata.com | Official download page requires registration; historical packages and automated services have separate access levels. | Account and confirmed download/API entitlement. |
| www.ivolatility.com | Official documentation describes subscription/pay-per-use historical options data. | Account, API credentials and dataset access. |
| www.oanda.com/currency/historical-rates | Current historical converter offers limited viewing; historical download/API access requires separate access. | Historical-data download/API entitlement. Existing ECB FX data remains available. |
| stats.oecd.org | Connected through current OECD SDMX Data Explorer API; enabled. | None for configured public dataset. |
| mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | Monthly factor ZIP adapter and four catalog series added; fixture-tested. Repeated live HTTPS downloads failed with connection reset/TLS errors from this environment. Disabled by default. | Successful network access to the official archive, followed by live verification. |

Official references: [OECD API](https://www.oecd.org/en/data/insights/data-explainers/2024/09/api.html),
[French library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library.html),
[Nasdaq access tools](https://next-pro.cdn.data.nasdaq.com/accesstools),
[EODData download access](https://www.eoddata.com/download.aspx),
[IVolatility FAQ](https://www.ivolatility.com/faq/),
[OANDA historical converter](https://www.oanda.com/currency-converter/en/historical-currency-converter/).

## Connected data

`US.OECD.CLI.AMPLITUDE`: US monthly amplitude-adjusted composite leading indicator,
index units, from `OECD.SDD.STES,DSD_STES@DF_CLI/USA.M.LI.IX._Z.AA.IX._Z.H`.
First import: **862 observations, January 1955–October 2026**, stored in Bronze, raw response archive,
per-batch Parquet and Silver. This is an index level, not a growth rate or trading signal.

`US.FF.MKT_RF.M`, `US.FF.SMB.M`, `US.FF.HML.M`, `US.FF.RF.M`: US monthly
market excess return, size, value and risk-free returns from `F-F_Research_Data_Factors_CSV.zip`.
Values retain percent units; annual summary rows are excluded and -99.99/-999 missing codes become null
numeric values with original text preserved. **No French observations have been loaded.**

Both adapters refresh full history to capture revisions; identical facts deduplicate through the existing
ingester. Raw files are archived before Bronze insertion. Neither source supplies historical release
vintages: Silver uses ingestion-time availability and `pit_reliable = FALSE`. Historical dates must not
be treated as dates when these revised values were originally knowable. OECD responses are checked against
the configured dimensions and unit multiplier; multi-series responses fail instead of mixing observations.

```bash
PYTHONPATH=src python3 -m macrodb.cli ingest --provider oecd
PYTHONPATH=src python3 -m macrodb.cli build-silver --series US.OECD.CLI.AMPLITUDE

# Retry French explicitly once connectivity works (explicit selection permits disabled providers):
PYTHONPATH=src python3 -m macrodb.cli ingest --provider french
PYTHONPATH=src python3 -m macrodb.cli build-silver --series US.FF.MKT_RF.M US.FF.SMB.M US.FF.HML.M US.FF.RF.M
```

No account creation, paid subscriptions or third-party purchases were performed.
