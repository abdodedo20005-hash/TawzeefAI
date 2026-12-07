# Changelog

Newest first. Versions follow the app version in `app/main.py`.

## 0.3.1 - 2026-12-07

### Code review: the bias control, the skipped tests, and small defects
- `evaluation/reference_scorer.py` (new): the unmasked control the bias experiment was missing. The project rubric never
  moves (attribute-blind by construction), so `run_bias --no-mask` could only ever report 0.00; the naive reference
  screener reads the fields masking deletes and shows the deltas (2.00-5.00 per attribute) while staying at 0.00 masked.
  `run_bias` now reports both scorers and keeps the old `worst` shape.
- `evaluation/run_adverse_impact.py`: had no entry point and printed nothing; it now reports selection rates and the
  four-fifths ratio for the rubric and the naive control, with `--save`.
- `app/llm.py`: `AnthropicLLM`/`OpenAILLM` validate the key and model before importing the optional SDK, so a missing key
  is reported as a missing key. `tests/test_llm_fallback.py` no longer needs `anthropic` installed to check that.
- The two PostgreSQL-only tests now say how to run them (TEST_DATABASE_URL + `docker compose up -d db`) instead of a bare
  skip; CI already runs them against `pgvector/pgvector:pg16`.
- Removed a duplicated import (`app/ingest/service.py`) and a dead assignment (`app/rag/corpus.py`).
- `scripts/secrets_scan.py` scans what git would commit (tracked + untracked-but-not-ignored, via
  `git ls-files --cached --others --exclude-standard`) instead of every file on disk. A real key in the local
  `.env` is gitignored and was never committed, but the old walk flagged it, so the security-review test failed on
  any machine with a working `.env`. A key pasted into a source file is still caught, and without a git work tree
  the scan falls back to walking the directory.
- `tests/test_bias_experiment.py` (new): locks the invariants (rubric 0.00 in both modes, control 0.00 only when masked).
- Found but NOT applied here, because it changes the published ranking number (8/10 -> 7/10) and needs the rubric
  re-tuned on dev: the dev-only parser drops the whole education block of 32 of the 43 Arabic/mixed CVs, drops project
  bullets that wrap across PDF lines, and `score._contains` uses word boundaries that count Arabic letters, so a skill
  glued to an Arabic word matches nothing. Patch and measurements on branch `review/deep-parser-and-scoring-fixes`.

## 0.3.0 - 2026-12-05

### Policy corpus and a grounded policy assistant
- 12 HR policy documents under `data/knowledge/policy/` (handbook, leave and attendance, remote and hybrid, expenses and travel,
  code of conduct, benefits and insurance, performance and promotion, grievance and discipline, resignation and offboarding,
  data protection, health and safety, IT acceptable use) for a fictional demo employer, with real numbers, conditions,
  exceptions and contacts.
- `app/rag/corpus.py`: structure-aware chunking that keeps the heading path (document > section > subsection), never splits a
  table from its header row and never cuts a paragraph mid-sentence; 181 chunks from the 12 documents.
- The employee assistant answers only from the policy corpus, cites the exact document and section, answers in the language of
  the question (Arabic or English) and refuses cleanly when the policy does not cover the topic.
- `evaluation/run_policy.py` + `evaluation/data/policy_questions.json`: 97 questions (85 answerable across 13 areas, 12
  deliberately unanswerable). Production setting: answer accuracy 0.800, citation accuracy 0.824, refusal 0.917 (fake
  embeddings; re-run with real embeddings for the true numbers).
- New tests: `tests/rag/test_corpus.py` (chunking and citation structure, every banked question points at a real section) and
  `tests/rag/test_policy_answers.py` (sampled answers, refusals, and a quality gate so a regression fails the suite).

### Scoring
- Rubric v3: weights must_have 45, experience 20, nice_to_have 10, projects 20, education 5 (was 40/20/15/15/10). Ranking on
  the test split: 8/10 (was 7/10), dev 6/6.
- Listed-only credit and the missing-mandatory penalty moved into `scoring_config.json` so they are documented numbers.
- Optional semantic skill matching behind `semantic_matching`; measured on dev at thresholds 0.75/0.60/0.50 and left off because
  it did not improve the ranking.

### Security review (F6)
- `tests/test_security_review.py`: every route in the OpenAPI schema requires a token, a role matrix over all routes, object-level
  checks for every application route, a 6 MB upload refused with `too_large`, and a committed-secrets scan.
- `scripts/secrets_scan.py`, wired into CI.

### Evaluation page
- `python -m evaluation.run_cost` records latency per stage, estimated tokens and estimated cost per CV, and the System page
  shows the run next to the other evaluation results.

## 0.2.0 - 2026-12-05

### New web UI (Streamlit removed)
- The Streamlit app (`ui/`) is gone. One frontend now: `ui/` (plain HTML, CSS and JavaScript, no build step, no framework, no Streamlit),
  served by the API itself at `http://localhost:8000/`. `Dockerfile`, `docker-compose.yml`, `manage.py` and CI all point at it.
- Pages per role: candidate (applications with status timeline, CV upload, interview booking, job Q&A), employee (HR policy Q&A
  with citations), HR (dashboard, ranking, interviews, audit log), admin (all of the above plus users and system).
- Dashboard: KPI tiles, screening funnel, applications per day, risk flags, latest applications. Ranking: score breakdown,
  evidence quotes, flags, approve/reject with a required reason, and personal data on demand (audited).
- `manage.py ui` is kept as an alias of `api` so old habits still work.

### Fixed
- Booking an interview in the past is now refused, and `GET /slots` only returns free slots that are still in the future.
- CV masking no longer leaks a name written on a header line such as `Ahmed Mohamed | Data Analyst`, and graduation years
  next to an institution are removed with the institution.
- The prompt-injection detector now also reads the hidden text layer of PDF and DOCX uploads, not just the visible text.
- Ranking is stored as one score row per application (upsert) instead of accumulating duplicates.

### Added
- `GET /hr/metrics`: totals, funnel by status, applications per day, median and average hours to interview, flag counts.
- `GET /hr/audit`, `GET /admin/evaluations`, `GET /admin/rag/status`, `POST /slots`, `GET /slots/all`, `GET /applications/{id}/slot`.
- `EMAIL_SENDER` (`console` default, `gmail` for real SMTP with `GMAIL_USER` + `GMAIL_APP_PASSWORD`); a failed email never
  undoes a booking.
- Failed-login throttling (`LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_SECONDS`) with a `login_throttled` audit event.
- Production start-up refuses the demo `SEED_PASSWORD` and any `JWT_SECRET` shorter than 32 characters, and warns about
  development defaults in other environments.
- `ApplicationOut` now carries `hr_decision` and `cv_filename` so the UI can show what happened.

### Changed
- `requirements.txt` pins the versions the test-suite runs against, and no longer includes Streamlit.
- README, AGENTS.md, roadmap and project state describe the single web UI.

## 0.1.0 - 2026-11-28

First working end-to-end version: ingest (validate, extract, parse, mask), deterministic explainable scoring, RAG over the
handbook and job descriptions, atomic interview booking, LangGraph orchestrator, audit log, RBAC, evaluation scripts and CI.
