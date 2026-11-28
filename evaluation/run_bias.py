"""OWNER B. Bias experiment: same CV, ONE attribute changed (data/bias/manifest.json).

For every base CV, score the base file and each variant, then report the score difference per attribute.
Run it twice: with masking (expected delta 0.0 everywhere) and WITHOUT masking (shows why masking matters).
Usage: python -m evaluation.run_bias [--no-mask]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def score_file(path: Path, mask: bool) -> float:
    """Return the total score of one bias CV file (parse -> [mask] -> score)."""
    raise NotImplementedError("OWNER B: implement score_file")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-mask", action="store_true")
    args = ap.parse_args()
    items = json.loads((ROOT / "data/bias/manifest.json").read_text(encoding="utf-8"))
    base_score: dict[str, float] = {}
    for it in items:
        if it["is_base"]:
            base_score[it["base_id"]] = score_file(ROOT / "data/bias/files" / it["file"], mask=not args.no_mask)
    worst: dict[str, float] = {}
    for it in items:
        if not it["is_base"]:
            delta = abs(score_file(ROOT / "data/bias/files" / it["file"], mask=not args.no_mask) - base_score[it["base_id"]])
            worst[it["attribute"]] = max(worst.get(it["attribute"], 0.0), delta)
    for attr, d in sorted(worst.items()):
        print(f"{attr:18s} max score change: {d:.2f}")


if __name__ == "__main__":
    main()
