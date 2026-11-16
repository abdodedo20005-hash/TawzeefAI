"""OWNER B. Measure ranking quality on the TEST split (target: >= 8 of 10 cases pass).

Usage: python -m evaluation.run_ranking [--split test|dev] [--draft]
Fill in `rank_candidates` (parse -> mask -> score for each CV of the case, sort by total, descending).
Tune thresholds on --split dev only; report numbers from --split test.
"""
import argparse
import json
from datetime import date
from pathlib import Path

from evaluation.metrics import case_passes, spearman

ROOT = Path(__file__).resolve().parent.parent


def rank_candidates(case: dict) -> list[str]:
    """Return the case's candidate cv_ids ordered best -> worst using the real pipeline."""
    raise NotImplementedError("OWNER B: implement with parse_cv -> mask_pii -> score_candidate")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    ap.add_argument("--draft", action="store_true", help="use ranking_cases.DRAFT.json")
    args = ap.parse_args()
    name = "ranking_cases.DRAFT.json" if args.draft else "ranking_cases.json"
    cases = [c for c in json.loads((ROOT / "evaluation/data" / name).read_text(encoding="utf-8")) if c["split"] == args.split]
    rows = []
    for c in cases:
        actual = rank_candidates(c)
        rows.append(dict(case_id=c["case_id"], passed=case_passes(c["expected_order"], actual),
                         spearman=round(spearman(c["expected_order"], actual), 3), actual=actual, expected=c["expected_order"]))
    passed = sum(r["passed"] for r in rows)
    print(f"{passed}/{len(rows)} cases passed ({args.split})")
    out = ROOT / "evaluation/results" / f"ranking_{args.split}_{date.today()}.json"
    out.write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
