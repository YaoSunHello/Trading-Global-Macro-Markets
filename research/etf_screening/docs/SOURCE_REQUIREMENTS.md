# ETF screening: source inventory and data requirements (Milestone 1)

Date: 1 December 2026. Status: draft for owner review. Nothing was collected.

## What MacroDB holds now

- Listing `close` and `adj_close` for 38 of the 39 seed candidates (ETF07 has none), from Yahoo,
  not point-in-time. These are market prices, not NAV.
- No ETF NAV, matched benchmark total return, fee, AUM, holdings, bid/ask, structure or issuer evidence.
- No stored ETF volume. No GBP/USD series (needed for the GBP AUM thresholds).

## Requirements and candidate routes

| Input | Existing connector | Candidate route (not yet verified) |
| --- | --- | --- |
| Listing price, volume, distributions | Yahoo (disabled by default; personal use). Volume can be mapped; dividends need parser work | Same |
| FX for AUM thresholds | ECB, FRED | Add a series through the catalogue |
| NAV total return per ISIN | None | Issuer official exports; licensed vendor |
| Matched benchmark total return | None | Licensed index data; issuer-reported benchmark returns |
| OCF, AUM, inception, domicile, replication | None | Issuer product data and documents; licensed vendor |
| Holdings | None | Issuer holdings files; licensed vendor |
| Prospectus, annual report, collateral, lending | None | Issuer documents (manual evidence entry) |
| Bid/ask history | None | Exchange or licensed quote data |
| Issuer governance, closures | None | Regulator and issuer notices (manual evidence entry) |
| Product discovery lists | None | Exchange and issuer lists |

## Assessment of "query through the pipeline's API connectors"

- As a design it fits: all collection goes through MacroDB, with raw responses archived.
- The current connectors do not cover the screening evidence. New adapters or file imports are needed.
- Before any new connector: confirm coverage of the ISINs, terms permitting automated collection and
  storage, revision behaviour and cost. None of these has been confirmed for any route.
- Issuer websites: a search summary indicates the US iShares terms prohibit automated copying; no UK
  clause was surfaced. The terms pages were not read in full. Do not automate until checked.
- Paid vendors (for example EODHD, which advertises ETF fundamentals) are tier 2 in the source
  hierarchy (H10), below issuer and index documents. UCITS coverage and licence are unverified.
- Daily matched net-return index history is the hardest input. Search results suggest full daily MSCI
  history is not public. Without it, tracking error cannot be computed for the affected funds.
  Issuer-reported 1/3/5-year fund and benchmark returns could support tracking difference only;
  using them would be a recorded methodology change.

## Study window and minimums

Proposed, to be frozen later: 5 years of NAV and benchmark plus the initial observation (3 years
primary, 1 year diagnostic); 12 months of quote observations; 12 monthly AUM observations.
