# TawzeefAI annotation pack

An evaluation set for TawzeefAI built on **real Egyptian-market job postings** and **ten written test CVs**, so the
system can be measured on the market it is built for instead of on a public dataset that leaks. The postings are real;
the CVs are not, and the pack says so wherever a number appears.

Nothing in this pack contains a claim that the system improved. It contains the measurement. The numbers arrive when the
labels do.

## What is in the pack

| File | What it is |
|---|---|
| `TawzeefAI-annotation-sheet.xlsx` | The workbook you and a colleague fill in: 12 jobs, 10 CV slots, 120 pairs to label, 96 head-to-head comparisons. Tabs: README, LabelGuide, Jobs, JobText, CVs, Pairs, Pairwise, SystemScores. |
| `annotation_eval.py` | Scores every pair with the project's real scorer and reports kappa, agreement, recall@5, MRR. |
| `build_pairwise.py` | Turns your labels into extra head-to-head comparisons for the weight fit. |
| `fit_weights.py` | Fits the rubric weights to those comparisons, with bootstrap intervals and a held-out check. |
| `run_with_embedder.md` | How to measure the embedding swap (bge-m3 / multilingual-e5) on the same labels. |
| `jobs12.json` | The 12 job specs in machine-readable form (same content as the Jobs tab). |
| `cvs/` | The ten test CVs, `CV01.docx` to `CV10.docx`. Written for this pack, not real people's CVs. PDF or DOCX only, which is what the app accepts. |

## The 12 jobs

Real postings from Wuzzuf, all Cairo/Giza, collected 8 December 2026. Each row in the Jobs tab carries its source URL.

| id | role | posting |
|---|---|---|
| J01 | data analyst | EpsilonAI — Data Analyst, Analytics & Knowledge Delivery (Nasr City) |
| J02 | data analyst | Carina Wear — Junior Data Analyst (Cairo) |
| J03 | data analyst | Bokra — Data Analyst (Maadi) |
| J04 | frontend | GPS — Frontend Developer (Heliopolis) |
| J05 | frontend | Exsys Solutions — Senior React Front-End Developer (Nasr City) |
| J06 | backend | Egypt Gold — Backend Developer (Cairo) |
| J07 | backend | NAWA Intelligent Systems — Senior .NET Backend Developer (Cairo) |
| J08 | digital marketing | Digital Marketing Specialist (Downtown, Cairo; employer not disclosed on the posting) |
| J09 | digital marketing | NiftyByte — Digital Marketing Specialist (Downtown) |
| J10 | data scientist | EpsilonAI — Data Scientist, ML & Generative AI (Nasr City) |
| J11 | data scientist | Spinneys Egypt — Data Scientist (Maadi) |
| J12 | ML engineer | Machine Learning Engineer, Mid-Senior (New Cairo; employer not disclosed) |

Four more postings were fetched and dropped: one page was a stub, two were near-duplicates of a role already listed, one
had a requirements block too thin to map. The full text of all 16 is kept in `jobs_fetched.json` if you want them.

**The skill spec is mapped, not copied.** Each posting is mapped onto the project's own skill vocabulary by alias
matching against the matching role template, and the Jobs tab shows what matched and what did not. Rows marked
`WEAK - only 1 must-have matched` (J08, J09) are marketing postings whose wording (SEO, SEM, content marketing) is not in
the marketing template's alias list. Fix those rows before labelling, or the score for those jobs will be wrong.

## The ten CVs

`CV01` to `CV10` in `cvs/`, listed in the CVs tab with a target role each. They were written for this pack.

**They are written test documents, not real CVs.** Invented names, invented employers, invented contact details that
are obviously not real (`candidate.cv01@example.com`, `01000000001`). No real person is described. They are not a
sample of Egyptian candidates and nothing measured on them says anything about real candidates: any result from this
workbook is a measurement on these ten documents only. If a slide or a report quotes a number from here, that sentence
belongs next to it.

| file | who it is | target role |
|---|---|---|
| CV01 | three short stints in retail and food reporting, a 14-month gap, SQL and Excel but no dashboard tool | data analyst |
| CV02 | one year in a product team plus six months freelance, React but no TypeScript | frontend developer |
| CV03 | four years on payment services, Python and PostgreSQL, one bullet written in Arabic | backend developer |
| CV04 | two years of social content and GA4 reporting, never ran a paid budget | digital marketing |
| CV05 | five years of packaging and identity, two hand-coded HTML and CSS pages | graphic designer |
| CV06 | four years writing requirements in banking, with SQL and Power BI on the side | business analyst |
| CV07 | seven years of IT support, scripts in Python, no university degree | IT support engineer |
| CV08 | two years of Flutter apps, one four-month stint, some React Native | mobile developer |
| CV09 | 2026 graduate, GPA 3.8, no work experience at all, three coursework projects | no clear direction |
| CV10 | seven years in accounting retraining into data, plain formatting, two spelling mistakes | career switcher |

They are deliberately not written to the twelve postings. Some pairs are obvious and many are arguable, which is what
makes the two annotators' agreement worth measuring: if every pair were obvious, kappa would come out near 1.0 and
would say nothing.

### What the system scores on them today, before any labels exist

120 pairs, shortlist threshold 60: **12 clear 60**, 8 sit between 40 and 60, 100 score below 40. Mean 14.8, median 2.5,
highest 90.0. Three postings (J10, J11, J12, the two data-scientist roles and the ML engineer role) have no CV above the
bar at all; no posting has every CV above it.

That is a description of the system on these ten documents. It is not an accuracy figure: there are no human labels
yet, so it cannot say whether any of those scores is right.

## What you do

1. **CVs tab.** Ten CVs, one file per row, in `cvs/`. Ten files are already there and listed in the CVs tab, so the
   harness runs today. Replace any of them with a real CV of your own if you have one, and keep the file names the same
   or update the CVs tab to match. Ten is the number the pair grid is built on: each job is scored against all ten,
   which is what makes a top-5 ranking meaningful. If you have fewer, the harness still runs and says how many it
   loaded.
2. **Pairs tab.** Two people label all 120 pairs independently. Do not discuss a pair before both labels are written;
   the disagreements are the measurement.
3. **Pairwise tab.** For the 96 head-to-head rows, pick A, B or tie. These are what the weight fit uses. You can skip
   them at first: `build_pairwise.py` derives comparisons from the pair labels as well.
4. **Save the workbook as .xlsx back into the pack folder**, next to `annotation_eval.py`. Keep the file name or
   change it, but pass the name you saved to `--sheet`.

Then, from inside the pack folder (the folder holding `annotation_eval.py` and the workbook):

```bash
# 1. score the pairs: kappa, agreement, recall@5
python annotation_eval.py --sheet TawzeefAI-annotation-sheet.xlsx --cvs cvs --write-scores

# 2. (optional) derive extra comparisons from your labels, then fit the weights
python build_pairwise.py --sheet TawzeefAI-annotation-sheet.xlsx
python fit_weights.py --report reports/annotation_report.json \
    --sheet TawzeefAI-annotation-sheet-pairwise.xlsx \
    --config ../TawzeefAI/data/config/scoring_config.json
```

Use the project's own interpreter if the system `python` has no `openpyxl`:
`/path/to/TawzeefAI/.venv/bin/python` (Windows: `..\TawzeefAI\.venv\Scripts\python.exe`). The eval writes
`reports/annotation_report.json` and `TawzeefAI-annotation-sheet-scored.xlsx`; your own workbook is not modified.

`annotation_eval.py` finds the repo by looking in the current folder and up to two folders above it, for a folder named
`TawzeefAI` (or one containing `app/contracts.py`). If yours lives somewhere else, add `--repo /path/to/TawzeefAI`.
Same for `--config` in `fit_weights.py`: it is a plain path, so `../TawzeefAI/...` only works when the pack sits beside
the repo.

## What the numbers will and will not say

**Will say**, if it comes out this way: on 120 pairs from the Egyptian market, the system agrees with human reviewers
about as often as two human reviewers agree with each other. That is the sentence worth putting in a deck, and it is
stronger than any AUC on a public dataset, because the labels and the data are yours.

**Will not say** that the system beats a human, or that it generalises beyond these twelve postings and ten CVs. With
120 pairs the recall@5 estimate has a wide interval: treat anything under about 0.15 as unresolved, and never compare two
configurations whose difference is smaller than that.

**The postings are real and the CVs are written test documents**, so every number here measures the rubric on those
ten documents. It does not measure accuracy on real candidates, and the deck line has to say so.

**Kappa is the number to watch first.** If the two annotators agree at kappa 0.5, no system can be shown to agree with
"the truth" above that ceiling, and the honest framing becomes "the labels themselves are noisy", which is a finding, not
a failure.

## Why this instead of the public dataset

The fine-tuning experiment ran on `cnamuangtoun/resume-job-description-fit`. Measured on that data: 643 unique resumes
and 351 unique job posts across 8,000 rows, and **476 of the 477 resumes in its test split also appear in its train
split** (99.9% of test rows). A model can score there by recognising a resume it has already read. That is why the v2
result (AUC 0.617 on the official test split) could not support a claim about Egyptian candidates, and why this pack
exists.

The public dataset also declares no licence, so nothing from it — rows or trained weights — should go into the repo or
the demo bundle.
