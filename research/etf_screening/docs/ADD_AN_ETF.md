# Adding an ETF and re-scoring

Applies to the efficiency scorecard (plan Part M, efficiency component only). Takes about five minutes plus the download.

## 1. Decide where it belongs

Open `config/etf_screening/segments.yaml` and find the sub-asset class (`segment_id`) whose exposure the fund tracks.
If none fits, add a new segment there first (copy a neighbour; use an existing `asset_class` from
`asset_classes.yaml` and an existing or new `peer_group`). Funds are only compared inside one segment (plan B5.8).

## 2. Save the files

Create `data/etf_screening/inbox/<ISIN>_<ticker>/` and save the issuer files, original names kept. What each reader needs
to recognise the folder:

| Issuer | File that must be present | Also save |
| --- | --- | --- |
| iShares | `*_fund.xls` | `*_holdings.csv`, factsheet |
| State Street | `navhist*.xlsx` | factsheet PDF, `holdings-daily*.xlsx`, KIID |
| Xtrackers (DWS) | `DWS_UKKIID*.pdf` | `HistoricalData*.xlsx`, `Constituent*.xlsx`, product page PDF |
| Vanguard | `Historical Prices*.xlsx` | factsheet, holdings |
| Invesco | `*_factsheet_en*.pdf` | `Top_10_exposures-holdings.xlsx`, `View_Basket_Constituents-holdings.xlsx` |

A fund from a **sixth issuer** needs a new reader first (copy the closest `read_<issuer>.py`, register it in `score.py`
`READERS` and `build_factual_table.py` `ISSUERS`, add tests). Record the gaps in `missing.txt` in the folder.

## 3. Add one row to `config/etf_screening/etfs.yaml`

```yaml
- isin: IE00B5BMR087
  ticker: CSPX
  name: iShares Core S&P 500 UCITS ETF USD (Acc)
  issuer: iShares            # iShares | State Street | Xtrackers | Vanguard | Invesco
  segment_id: EQ-US-LARGE
  role: comparison           # primary = the segment's first fund; comparison = an extra fund to benchmark it
```

A segment may have at most one `primary` and any number of `comparison` funds.

## 4. Run

```
PYTHONPATH=src:. python3 -m research.etf_screening.score
```

About 20 seconds. Add `--no-read` to reuse the latest reader outputs when only `scoring.yaml` changed. The run stops with
a plain message if `etfs.yaml` is invalid, a folder is missing, or the readers did not pick the fund up (wrong file names).
Output: `data/etf_screening/processed/scorecard_<stamp>/` (`scorecard.csv`, `scorecard.xlsx`, `manifest.json`).

## 5. Read the result

- Each fund keeps its anchored rating, so adding a fund never changes another fund's score.
- A segment switches to within-segment percentile rating once it holds 10 or more funds (plan M5).
- Rating 3 or above = Use; 2 to under 3 = Look for alternatives; under 2 = Seek better ETFs.
  When a fund is flagged, add candidate funds as `comparison` rows and re-run to see whether one is better.
- Check `score_flags`, especially `check_return_basis` and `efficiency_incomplete`, and `confidence`.

## Limits

Efficiency component only. Gates (Eligibility, Fit), tradability, structure and issuer ratings are not assessed, so no
fund is Approved by this scorecard. Anchors are provisional and uncalibrated (`config/etf_screening/scoring.yaml`).
Changing an anchor changes every score: edit the file, re-run, and record why in `study_plan.yaml`.
