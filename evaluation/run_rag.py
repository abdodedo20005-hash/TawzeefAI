"""OWNER C. Measure retrieval and answer quality on evaluation/data/qa.json (TEST split).

Report a table for 4 settings: vector only / hybrid / hybrid + metadata filter / hybrid + filter + rerank, with
hit@3 (right page retrieved), citation correctness, answer key_facts coverage, and 'not found' behaviour on the
unanswerable questions. Job questions (type == 'job'): is expected_job_id the top retrieved job?
Usage: python -m evaluation.run_rag [--split test]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def evaluate(items: list[dict]) -> dict:
    raise NotImplementedError("OWNER C: implement evaluate() with the 4 retrieval settings")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="test")
    args = ap.parse_args()
    items = [q for q in json.loads((ROOT / "evaluation/data/qa.json").read_text(encoding="utf-8")) if q["split"] == args.split]
    print(json.dumps(evaluate(items), indent=2))


if __name__ == "__main__":
    main()
