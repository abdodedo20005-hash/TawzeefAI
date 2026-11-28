"""Adverse-impact summary using the four-fifth rule."""
from statistics import mean


def four_fifth_ratio(selection_rates: dict[str, float]) -> dict[str, float]:
    if not selection_rates:
        return {}
    minimum = min(selection_rates.values())
    maximum = max(selection_rates.values())
    if maximum <= 0:
        return {name: 0.0 for name in selection_rates}
    return {name: round(value / maximum, 4) for name, value in selection_rates.items()}


def summarize_groups(group_scores: dict[str, list[float]]) -> dict[str, dict]:
    rates = {group: mean(scores) for group, scores in group_scores.items()}
    ratios = four_fifth_ratio(rates)
    return {group: {"mean_score": round(rates[group], 4),
                    "four_fifth_ratio": ratios[group]} for group in sorted(rates)}
