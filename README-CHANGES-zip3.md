# Zip 3: the policy Q&A now answers questions it used to refuse

Unzip over `D:\graduation\final\TawzeefAI` with `unzip -o`. Every file sits at its repo-relative path and overwrites
exactly that file. No Dockerfile change, no new dependency, no embedding model: the image stays the same size.

## What was wrong

The policy assistant refused questions whose answer is in the corpus. Two causes:

1. The gates only compared the question's own words against the corpus, so any wording the lexicon did not carry was
   treated as off-topic ("when do I get paid" against "pay cycle").
2. When the gates did let the question through and retrieval found the right section, the model was asked to answer from
   the context and often replied "not found" if the context was a table or a tier list, and that refusal was returned
   even though the deterministic extraction had already found the answer.

## What changed

| File | Change |
|---|---|
| `app/rag/answer.py` | `_llm_answer` prompt now says: if the context is a table or a tier list, answer with the tiers instead of "not found"; refuse only when the context does not contain the topic. `answer_from_hits` no longer returns a model "not found" when the gates passed and the best hit covers every word of the question (`fully_covered`) - it returns the deterministic extraction instead. The gates now read the question's own words (`analyze_query`) for the unknown-topic check, and the expanded groups for retrieval and coverage. |
| `app/rag/retrieve.py` | `rewrite_query` runs for every question when a real LLM is configured, not only for Arabic, and the prompt asks for keywords plus synonyms. New `expand_question()` returns the expanded text and the word groups; `retrieve` uses it. |
| `app/rag/text.py` | New `apply_phrases()` maps multi-word phrases to their canonical form before tokenising ("paid time off", "days off", "pto", "holiday days" to annual leave; "company car" to the company car scheme; "work from home" to remote hybrid home; Arabic "شهادة خبرة" to reference letter, "بره مصر" to abroad, "صندوق المعاش" to retirement contribution). Around 90 new Arabic lexicon entries and a set of English aliases (entitled/entitlement, payday/pay cycle, trip/travel, letter/reference, fund/retirement contribution, spend/expense limit, raise/submit, keep/retain, cv/cvs). A few stopwords added in both languages; `need` is no longer a stopword. |
| `evaluation/data/policy_paraphrases.json` | New. 88 questions: 74 answerable, three to four phrasings per area across all twelve policy documents, Arabic and English, plus 14 unanswerable ones. |
| `evaluation/run_policy_paraphrases.py` | New runner. `--topic`, `--lang`, `--id`, `--save`, `--quiet`. Prints pass or fail per question with the reason, then per topic, per language and totals, and exits 1 if an unanswerable question is answered. |
| `manage.py` | New command: `python manage.py eval-policy`. |
| `tests/rag/test_answer_quality.py` | Four new tests: a table answer survives a model "not found"; the same in Arabic; the model's answer still wins when it answers; an uncovered question is refused even when the model answers it. |
| `README.md` | Policy table updated to the new numbers (0.812 answer, 0.835 citation at the production setting), the paraphrase set documented, the `eval-policy` command added to the command table, test counts updated to 524, and the held note on volume ownership in section 12 (SQLite file inside a named volume; use `/srv/uploads`). |

## Before and after, per topic

Both columns are the same 88 questions run through the real answer path on SQLite with fake embeddings and no LLM key.
"Before" is the zip-2 tree, "after" is this tree.

| Topic | Before | After |
|---|---|---|
| leave | 4/8 | 7/8 |
| hours | 4/6 | 5/6 |
| remote | 3/6 | 5/6 |
| expenses | 4/6 | 6/6 |
| conduct | 4/6 | 6/6 |
| benefits | 4/6 | 6/6 |
| performance | 3/6 | 4/6 |
| grievance | 3/6 | 4/6 |
| resignation | 2/6 | 5/6 |
| privacy | 3/6 | 5/6 |
| safety | 2/6 | 5/6 |
| IT | 3/6 | 6/6 |
| unanswerable (must refuse) | 13/14 | 14/14 |
| **total** | **52/88** | **78/88** |
| English | 32/44 | 40/44 |
| Arabic | 20/44 | 38/44 |

The one unanswerable question that used to leak ("does the company pay for my MBA") is refused now: it was matching
"pay" in the leave document.

## The ten that still fail, and why

Every one of these is a missing synonym in the lexicon, not a gate that is too tight. Each is a phrase the corpus never
uses, so with no LLM key the question looks off-topic or lands on the neighbouring section.

| Question | What it does now | What it needs |
|---|---|---|
| `leave-ar-2` أنا ليا كام يوم أجازة | goes to parental leave | "ليا" (do I have) as a possessive, and "أجازة" alone mapped to annual leave |
| `hours-en-3` when is payday | salary review | "payday" already maps to pay cycle, but "when is" pulls the review section |
| `remote-ar-1` ينفع أشتغل من البيت كام يوم في الأسبوع | handbook, then safety | the weekly-days phrasing needs "كام يوم في الأسبوع" mapped to the hybrid allowance |
| `perf-en-2` how is the annual bonus calculated | leave document | "bonus" needs to outweigh "annual", which is a leave word |
| `perf-ar-3` أترقى إزاي؟ | 3.4 instead of 3.1 | "أترقى" is in the lexicon but ranks the development section first |
| `griev-en-1` how do I raise a formal grievance | handbook 6.2 | "raise" maps to submit; the grievance document needs to win the rerank |
| `griev-en-2` what are the disciplinary stages | 1.1 informal | "stages" needs the formal-stage table, not the informal first step |
| `resign-ar-1` لازم أقدم استقالتي قبلها بكام يوم | 3.2 equipment | "قبلها بكام يوم" (how many days before) needs the notice-period mapping |
| `privacy-ar-1` بتحتفظوا بالسير الذاتية قد إيه؟ | 1. Principles | "بتحتفظوا بالسير الذاتية" needs the retention rule for CVs |
| `safety-ar-3` الشغل من البيت لازم يكون فيه إيه؟ | 4.3 instead of 4.1 | the home-workstation question needs to prefer 4.1 |

With an LLM key configured the rewrite step turns nine of these ten into the right answer in a stubbed test (the model
supplies the keyword the lexicon lacks). The Arabic retention question still misses, and that is the first thing to look
at next.

## Measurements that changed, and one that did not

`python -m evaluation.run_policy --all-modes` on this tree: vector 0.553 / 0.553 / 0.847 / 1.000, hybrid 0.647 / 0.647 /
0.941 / 1.000, hybrid_filter 0.741 / 0.788 / 0.941 / 1.000, hybrid_filter_rerank **0.812 / 0.835 / 0.965 / 1.000**. The
same run on the zip-2 tree gives 0.800 / 0.824 at the production setting, so only the production setting moved, and it
moved up.

The handbook table in section 4 of the README is untouched. Those figures came from a run with a real embedding provider
on 2026-12-12, and an offline re-run of the same tree does not reproduce them (0.76 against 0.72 on vector hit@3), so
replacing them with numbers from my machine would make the table less comparable, not more.

## Tests

`python -m pytest -q` on this exact tree: **524 collected, 522 passed, 2 skipped** in 58 seconds. The two skips need a
real PostgreSQL. `python manage.py eval-policy`: 78/88, exit 0.
