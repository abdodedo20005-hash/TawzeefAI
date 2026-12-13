# Zip 5: choose the document first, then the section inside it

Unzip over `D:\graduation\final\TawzeefAI` with `unzip -o`. Assumes zips 3 and 4 are applied. No Dockerfile change, no
dependency, no model.

## What changed

One file: `app/rag/retrieve.py`.

1. **The document is chosen before its sections are ranked.** Each of the twelve documents gets a score built from its
   own title and heading lines, idf-weighted against the question's own words. Headings are the document's own statement
   of what it covers, so they carry more per word than body text. That score is added to every chunk in the document, so
   once the document is right, its weaker sections still get the benefit of the doubt over a neighbour document that
   happens to share a word.
2. **Weak document scores do not steer.** If no document scores at or above `DOC_MIN` (0.34), the ranking falls back to
   the global order, so a question that genuinely spans documents is not forced into one.
3. **The question's own words now outrank the lexical scores.** The weights are `W_FLAT 0.02`, `W_OWN 0.25`,
   `W_REWRITE 0.02`, `W_TITLE 0.30`, `W_DOC 0.12`. Before this zip the reciprocal-rank-fusion score (vector + BM25) was
   the largest term and the semantic terms were small, which is why a document could win on shared vocabulary alone.

## How I measured it, given I have no key

I built an offline stand-in for the rewrite: a fixed soup of the corpus's tempting terms (annual bonus, discretionary,
payroll, final settlement, payslip, leaving, exit, performance rating, promotion, grievance stage, retention, home
workstation, harassment, reporting, notice period, expense claim) injected as if it were the model's keywords, for every
question. It is harsher than a real paraphrase, but it reproduces his failure mode: a rewrite that names the right
subject inside the wrong document. Same 88 questions, same tree, only the weights and the document step differ:

| Config | With the simulated rewrite | Clean (no rewrite) |
|---|---|---|
| zip 4 weights, no document step | 53/88 | 78/88 |
| **zip 5** | **70/88** | **78/88** |

The document step alone, at zip 4's weights, took the simulated-rewrite score from 53 to 69. Raising the heading and
own-word weights took it to 70 and stopped there; four settings around it gave 68 to 70, so it is a plateau, not a lucky
point. Clean stays at 78 throughout, so nothing was bought by hurting the no-key path.

## Numbers on the exact tree in the zip

- `python manage.py eval-policy`: 78/88, English 40/44, Arabic 38/44, refusals **14/14**. Same ten failures, all
  single-synonym gaps.
- `python -m evaluation.run_policy --all-modes`: production **0.835 answer / 0.859 citation** (zip 4: 0.812 / 0.835),
  answered 0.965, refusal 1.000. Vector, hybrid and hybrid_filter are untouched at 0.553, 0.647, 0.741 because the
  document step and the new weights only apply to the production setting.
- `python -m evaluation.run_rag --split test`: production hit@3 1.00, citation 0.92, key facts 0.68, answered 0.96,
  job top-1 0.90, top-3 1.00. Unchanged from zip 4.
- `python -m pytest -q`: 524 collected, **522 passed, 2 skipped** in 62 seconds.

## resign-ar-3 (هاخد شهادة خبرة؟), the regression he hit

I could not reproduce that refusal offline: without a key the question passes, and with my simulated rewrite it cites
the wrong document rather than refusing. So I cannot claim this zip fixes it, only that it removes the mechanism that
most plausibly produced it: with the rewrite weighted at 0.02 instead of equal to the question's own words, the gate now
sees the question's own words decide coverage. The refusal gate itself is untouched, so refusals stay at 14/14 and the
one question that used to leak (MBA tuition) still refuses.

If it still refuses after this zip, the one thing I need is the rewrite text for that question: run
`python manage.py eval-policy --id resign-ar-3` with the key set and paste what the model returned as keywords. With that
I can tell in one step whether the remaining cause is the rewrite or the lexicon, instead of guessing.

## What I would do next with more time

The remaining ten offline failures are all one missing synonym each, and the pattern is now clear enough to fix in a
batch: `ليا` as a possessive, `أترقى` ranking the right section, `قبلها بكام يوم` as a notice period, `بتحتفظوا بالسير
الذاتية` as CV retention, `الشغل من البيت` preferring the home-workstation section. That is a lexicon pass, not a
retrieval one, and it is the cheapest remaining win. After that, the honest next step is embeddings: a small
multilingual sentence encoder would fix cross-language matching properly, but it costs a few hundred megabytes in the
image, which is the trade he already rejected, so it stays off the table unless he changes his mind.
