"""Re-runnable ETF efficiency scorecard: validate the universe, read issuer files, build the table, score, write.

    PYTHONPATH=src:. python3 -m research.etf_screening.score              # full run (re-reads the inbox)
    PYTHONPATH=src:. python3 -m research.etf_screening.score --no-read    # reuse the latest reader outputs

Adding a fund: research/etf_screening/docs/ADD_AN_ETF.md. Efficiency component only; not an approval.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from research.etf_screening import build_factual_table as factual
from research.etf_screening import scoring
from research.etf_screening.common import sha256
from research.etf_screening.universe import load_universe

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data/etf_screening/processed"
READERS = ["read_ishares", "read_ssga", "read_dws", "read_vanguard", "read_invesco"]
CORE = ["ticker", "name", "segment", "role", "asset_class", "efficiency_rating", "efficiency_score", "efficiency_label",
        "efficiency_action", "borderline", "borderline_note", "confidence", "score_flags", "return_basis", "return_basis_evidence", "td_rating", "te_rating", "ocf_rating", "rating_method", "elements_used",
        "rating_tighter_anchors", "rating_looser_anchors", "rating_no_fee", "action_no_fee", "no_fee_changes_verdict", "td_used_bp", "td_window_years", "td_basis", "te_3y_monthly_bp", "fee_pct", "age_years", "peers_in_segment", "scope"]
NOTES = [
    ("What this is", "The efficiency component (35% of the plan's composite) of the ETF screening scorecard, Part M of the plan. Gates (Eligibility, Fit), tradability, structure and issuer are NOT assessed. Not an approval."),
    ("Ratings", "1-5 per element (lower value better), weighted TD 50% / TE 30% / fee 20% (M2); weights are rescaled over elements with data (M10). Score = 25 x (rating - 1)."),
    ("Method", "anchored: linear between the anchors for rating 5, 3 and 1 (sheet 'anchors', UNCALIBRATED). percentile: used only for a segment with at least 10 funds (M5)."),
    ("Tracking difference", "Annualised fund minus index, 3-year window; shortfall only is penalised. Positive TD above the fund's fee is rated 5 but flagged check_return_basis: the index return basis (net/gross/tax) is unverified."),
    ("Tracking error", "3-year, monthly sampling (owner decision). Blank for State Street, Vanguard and Invesco funds: no daily index history. Their factsheets may quote an issuer TE on an unknown basis; it is not used."),
    ("Confidence", "high: calculated from daily NAV and index, all three elements. medium: an element missing. low: TD is issuer-reported to two decimals of a percent (about 1bp resolution)."),
    ("Action", "Efficiency verdict only: rating 3 or above = Use; 2 to under 3 = Look for alternatives; under 2 = Seek better ETFs. To compare alternatives, add them to config/etf_screening/etfs.yaml with role: comparison and re-run."),
    ("Borderline", "A fund is borderline when its verdict changes if every anchor is scaled by 0.75 or 1.25 (scoring.yaml sensitivity). borderline_note says which way. Anchors are provisional, so treat borderline verdicts as unresolved."),
    ("No-fee alternative", "rating_no_fee removes the explicit fee element (TD 62.5% / TE 37.5%) to show the effect of the fee and tracking-difference double count (plan M4). Not the scored specification."),
    ("Return basis", "return_basis from config/etf_screening/benchmark_basis.yaml (python3 -I research/etf_screening/verify_benchmark_basis.py). unverified = the saved fund documents do not state it; return_basis_evidence gives the source."),
    ("Flags", "return_basis_unverified, efficiency_incomplete, limited_history, check_return_basis, tracking_error_sampling_disagrees (reader found daily/weekly/monthly TE disagree)."),
]


def run_readers():
    for module in READERS:
        print(f"reading: {module}", flush=True)
        result = subprocess.run([sys.executable, "-m", f"research.etf_screening.{module}"], cwd=ROOT,
                                env={**__import__("os").environ, "PYTHONPATH": f"{ROOT}/src:{ROOT}"}, capture_output=True, text=True)
        if result.returncode:
            raise SystemExit(f"{module} failed:\n{result.stdout[-1500:]}\n{result.stderr[-1500:]}")


def attach_basis(table):
    import yaml
    path = ROOT / "config/etf_screening/benchmark_basis.yaml"
    funds = yaml.safe_load(path.read_text(encoding="utf-8"))["funds"] if path.exists() else {}
    table = table.copy()
    table["return_basis"] = table["isin"].map(lambda i: funds.get(i, {}).get("basis", "unverified"))
    table["return_basis_evidence"] = table["isin"].map(lambda i: (funds.get(i, {}).get("source") or "not checked"))
    return table


def write(scored, cfg, output, stamp):
    output.mkdir(parents=True, exist_ok=False)
    core = scored[CORE].sort_values(["asset_class", "segment", "efficiency_rating"], ascending=[True, True, False])
    core.to_csv(output / "scorecard.csv", index=False, float_format="%.2f")
    anchors = pd.DataFrame([{"asset_class": k, "element": e, "rating5": v[e][0], "rating3": v[e][1], "rating1": v[e][2]}
                            for k, v in cfg["anchors"].items() for e in scoring.ELEMENTS])
    with pd.ExcelWriter(output / "scorecard.xlsx", engine="openpyxl") as book:
        core.to_excel(book, sheet_name="scorecard", index=False)
        scored.to_excel(book, sheet_name="all_columns", index=False)
        anchors.to_excel(book, sheet_name="anchors", index=False)
        pd.DataFrame(NOTES, columns=["topic", "note"]).to_excel(book, sheet_name="notes", index=False)
        book.sheets["scorecard"].freeze_panes = "C2"
        book.sheets["notes"].column_dimensions["A"].width, book.sheets["notes"].column_dimensions["B"].width = 22, 140
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    manifest = {"built_at": stamp, "status": "provisional_uncalibrated_not_an_approval", "funds": len(scored), "git_head": git,
                "scoring_yaml_sha256": sha256(scoring.SCORING), "etfs_yaml_sha256": sha256(ROOT / "config/etf_screening/etfs.yaml"),
                "code_sha256": {m: sha256(Path(__file__).with_name(m)) for m in ("scoring.py", "score.py", "universe.py", "build_factual_table.py")},
                "action_counts": scored["efficiency_action"].value_counts().to_dict(),
                "borderline": scored.loc[scored["borderline"], "ticker"].tolist(),
                "no_fee_spearman": round(float(scored["efficiency_rating"].corr(scored["rating_no_fee"], method="spearman")), 3),
                "no_fee_verdict_changes": scored.loc[scored["no_fee_changes_verdict"], "ticker"].tolist(),
                "benchmark_basis_sha256": sha256(ROOT / "config/etf_screening/benchmark_basis.yaml") if (ROOT / "config/etf_screening/benchmark_basis.yaml").exists() else None}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-read", action="store_true", help="skip the issuer readers and reuse their latest outputs")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    load_universe()                      # fails fast on a bad etfs.yaml row or missing inbox folder
    if not args.no_read:
        run_readers()
    table, inputs = factual.build()
    cfg = scoring.load_scoring()
    table = attach_basis(table)
    scored = scoring.with_diagnostics(table, cfg)
    output = args.output or PROCESSED / f"scorecard_{stamp}"
    write(scored, cfg, output, stamp)
    print(scored["efficiency_action"].value_counts().to_string())
    print(f"{len(scored)} funds -> {output}")


if __name__ == "__main__":
    main()
