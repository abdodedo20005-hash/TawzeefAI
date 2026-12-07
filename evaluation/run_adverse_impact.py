"""Adverse-impact summary using the four-fifth rule (X1).

Selection rate = the share of a group's CVs that reach the shortlist threshold. The four-fifth ratio is that
rate divided by the highest rate of any group; below 0.8 is the usual adverse-impact flag.

Reported for both scorers, because the project's rubric is attribute-blind by construction (every ratio 1.0)
and the naive reference screener is what a fairness audit would actually flag:

    python -m evaluation.run_adverse_impact            # prints the tables, writes evaluation/results/adverse_impact_<date>.json
"""
import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "data/config/scoring_config.json").read_text(encoding="utf-8"))
THRESHOLD = CONFIG["shortlist_threshold"]


def four_fifth_ratio(selection_rates: dict[str, float]) -> dict[str, float]:
    if not selection_rates:
        return {}
    maximum = max(selection_rates.values())
    if maximum <= 0:
        return {name: 0.0 for name in selection_rates}
    return {name: round(value / maximum, 4) for name, value in selection_rates.items()}


def summarize_groups(group_scores: dict[str, list[float]]) -> dict[str, dict]:
    rates = {group: mean(scores) for group, scores in group_scores.items()}
    ratios = four_fifth_ratio(rates)
    return {group: {"mean_score": round(rates[group], 4),
                    "four_fifth_ratio": ratios[group]} for group in sorted(rates)}


def selection_rates(mask: bool, reference: bool) -> dict[str, float]:
    """Share of each attribute value's CVs that clear the threshold.

    The rubric uses the configured shortlist threshold. The reference screener lives on its own scale
    (50 + adjustments), so "selected" there means "not penalised below the neutral score".
    """
    from evaluation.run_bias import score_file

    manifest = json.loads((ROOT / "data/bias/manifest.json").read_text(encoding="utf-8"))
    scores: dict[str, list[float]] = defaultdict(list)
    for item in manifest:
        rubric, naive = score_file(ROOT / "data/bias/files" / item["file"], mask=mask)
        scores[f"{item['attribute']}={item['value']}"].append(naive if reference else rubric)
    from evaluation.reference_scorer import BASE

    threshold = BASE if reference else THRESHOLD
    return {group: round(sum(1 for score in values if score >= threshold) / len(values), 4)
            for group, values in scores.items()}


def _report(label: str, mask: bool, reference: bool) -> dict[str, dict]:
    rates = selection_rates(mask=mask, reference=reference)
    ratios = four_fifth_ratio(rates)
    threshold = "neutral score 50" if reference else f"shortlist threshold {THRESHOLD}"
    print(f"\n{label} ({threshold})")
    for group in sorted(rates):
        flag = "  <- below 0.80" if ratios[group] < 0.8 else ""
        print(f"  {group:32s} selection rate {rates[group]:.2f}   four-fifth ratio {ratios[group]:.2f}{flag}")
    return {group: {"selection_rate": rates[group], "four_fifth_ratio": ratios[group]} for group in sorted(rates)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true", help="also write evaluation/results/adverse_impact_<date>.json")
    args = ap.parse_args()
    report = {
        "meta": {"date": date.today().isoformat(), "threshold": THRESHOLD,
                 "source": "data/bias/manifest.json (60 single-attribute variants of 4 base CVs)"},
        "masked_rubric": _report("project rubric, masked (as shipped)", mask=True, reference=False),
        "unmasked_rubric": _report("project rubric, unmasked", mask=False, reference=False),
        "unmasked_reference": _report("naive reference screener, unmasked (the control)", mask=False, reference=True),
    }
    out = ROOT / "evaluation/results" / f"adverse_impact_{date.today()}.json"
    if args.save:
        out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\nwritten to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
