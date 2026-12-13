# Zip 6: the synonym that caused a refusal, and a test that stops the next one

Unzip over `D:\graduation\final\TawzeefAI` with `unzip -o`. Assumes zips 3, 4 and 5 are applied. No Dockerfile change, no
dependency, no model. Ranking is untouched: zip 5's document-first weights stay exactly as they were.

## resign-ar-3, the real cause

"هاخد شهادة خبرة؟" (will I get a reference letter) was refused because of a synonym, not a rewrite and not a threshold.
`خبرة` was mapped to `experience`, and no policy document says "experience" - the section that answers the question is
09-resignation-and-offboarding.md > 5. References, and it says "reference". The phrase map made it worse: it turned
`شهادة خبرة` into `reference letter`, and the corpus never says "letter" either. So the question's rarest word had a
document frequency of zero, and the gate read that as a question about something the handbook does not cover. Any
rewrite would have been filtered through the same gate, which is why it refused with a key as well.

## What changed

| File | Change |
|---|---|
| `app/rag/text.py` | `شهادة خبرة` now maps to `reference`, the word the corpus uses. `خبرة` maps to `experience reference`, so the group survives in both the policy corpus and the job descriptions. While in there I swept every lexicon entry, every English alias and every phrase replacement against the corpus and fixed the ones whose target no document mentions: `ميعاد`/`آخر` (deadline -> "deadline submitted days"), `مستحقات`/`تسوية` (settlement -> "settlement payslip"), `صندوق` (fund -> "fund contribution"), `موبايل` (mobile -> "mobile phone device"), `عارضة` (casual -> "leave"). New `UNKNOWN_TOPIC_WORDS` lists the concepts the handbook is meant to lack (childcare vouchers, sabbaticals, relocation, stock options, MBA tuition, parking), so "missing on purpose" is written down instead of implied. New `dead_target()` decides whether a mapping points nowhere. |
| `tests/rag/test_lexicon_targets.py` | New. Fails if any Arabic mapping, English alias or phrase replacement points at a target where no word appears in any policy chunk and the target is not on the unknown-topics list. This is the class of bug that caused the refusal, so it now breaks the build instead of silently turning an answerable question into "I could not find this". Four tests, no database needed. |
| `README.md` | Test counts updated to 528 collected. |

## Why the gate itself is unchanged

I looked at relaxing "refuse when the rarest group has document frequency zero", and it does not survive contact with
the negatives. For "do you have an office dog policy", the framing word `office` is in the corpus and would cover the
question fully; only the dead word `dog` says the handbook does not cover it. The same shape is what a broken synonym
produces, so a gate that cannot tell them apart either refuses the reference-letter question or answers the office-dogs
one. The refusal rule stays, and the landmine is caught by the new test instead.

## Numbers on the exact tree in the zip

- `python manage.py eval-policy`: **78/88**, English 40/44, Arabic 38/44, refusals **14/14**. `resign-ar-3` now passes,
  citing Resignation and Offboarding Policy > 5. References.
- With the simulated rewrite from zip 5 (a fixed soup of tempting corpus terms): **69/88**, against 70/88 at zip 5 and
  53/88 at zip 4. The mapping fixes cost one point under that synthetic soup, because `صندوق -> fund contribution` and
  `ميعاد -> deadline submitted days` add words that also appear in other documents. I took the trade: a deterministic
  false refusal is the bug he reported, and a wrong citation under an artificially hostile rewrite is not the same kind
  of failure.
- `python -m evaluation.run_policy --all-modes`: production 0.835 answer / 0.859 citation / 0.965 answered / 1.000
  refusal. Unchanged from zip 5.
- `python -m evaluation.run_rag --split test`: hit@3 1.00, citation 0.92, key facts 0.68, job top-1 0.90. Unchanged.
- `python -m pytest -q`: 528 collected, **526 passed, 2 skipped** in 63 seconds.

## What is left

The same ten offline failures, all single-synonym gaps, none of them a refusal: `leave-ar-2` (ليا as a possessive),
`hours-en-3`, `remote-ar-1`, `perf-en-2`, `perf-ar-3`, `griev-en-1`, `griev-en-2`, `resign-ar-1`, `privacy-ar-1`,
`safety-ar-3`. That is one lexicon batch, and it is the next thing I would do.
