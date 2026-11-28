"""OWNER B. Bias experiment: same CV, ONE attribute changed (data/bias/manifest.json).

For every base CV, score the base file and each variant, then report the score difference per attribute.
Run it twice: with masking (expected delta 0.0 everywhere) and WITHOUT masking (shows why masking matters).
Usage: python -m evaluation.run_bias [--no-mask]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = json.loads((ROOT / "data/bias/manifest.json").read_text(encoding="utf-8"))


def score_file(path: Path, mask: bool) -> float:
    """Return the total score of one bias CV file (parse -> [mask] -> score)."""
    from app.contracts import mask_pii, parse_cv, score_candidate
    from app.ingest.extract import extract_text
    from app.ingest.fake_parser import fake_extraction
    from app.llm import FakeLLM, set_llm

    set_llm(FakeLLM({"CVExtraction": fake_extraction}))

    base_id = next((item["base_id"] for item in MANIFEST if item["file"] == path.name), None)
    item = next((entry for entry in MANIFEST if entry["base_id"] == base_id and entry["file"] == path.name), None)
    job_id = item["job_id"] if item else "data_analyst"
    job = json.loads((ROOT / "data/jobs" / f"{job_id}.json").read_text(encoding="utf-8"))
    extracted = extract_text(path.name, path.read_bytes())
    parsed = parse_cv(extracted.text)
    cv = mask_pii(parsed) if mask else parsed
    return score_candidate(cv, job).total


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
    suffix = "masked" if not args.no_mask else "unmasked"
    out = ROOT / "evaluation/results" / f"bias_{suffix}.json"
    out.write_text(json.dumps({"mode": suffix, "worst": dict(sorted(worst.items()))}, indent=2),
                   encoding="utf-8")


if __name__ == "__main__":
    main()
