# TawzeefAI: HR & Recruitment Screening Assistant

DEPI Capstone (Generative & Agentic AI Systems, Project 05). The AI recommends, HR decides: every score is
explainable, nothing is auto-rejected, every decision is audited.

## Quick start (Windows / Linux / macOS)
```bash
python -m venv .venv && .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                                  # Linux/macOS: cp .env.example .env  (then edit the secrets)
python manage.py up        # PostgreSQL + pgvector in Docker (needs Docker Desktop)
python manage.py seed      # demo users, 18 jobs, interview slots
python manage.py api       # web UI at http://localhost:8000/  -  API docs at http://localhost:8000/docs
python manage.py test      # whole test-suite
python manage.py all-up    # alternative: db + api, all in Docker (same URL)
```
Demo logins (password = `SEED_PASSWORD` from `.env`): `candidate1@`, `candidate2@`, `employee@`, `hr@`, `admin@` + `tawzeef.example.com`.
Tests also run on real PostgreSQL: set `TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/dbname`.

## Layout
| Path | What |
|---|---|
| `app/models.py` | all tables (users, jobs, applications, profiles, scores, status_history, audit_log, interview_slots, chunks) |
| `app/contracts.py` | **the interface between teammates** (data shapes + function contracts with done-criteria) |
| `app/status.py` | roles + the status state machine (no auto-reject) |
| `app/security.py` | JWT, `require_role()`, object-level access check (a candidate only sees their own application) |
| `app/audit.py` | append-only audit log (ORM guard + PostgreSQL trigger), PII redaction |
| `app/llm.py`, `app/embeddings.py` | the only places that talk to an LLM / embedding model; `fake` mode works with no key |
| `app/routers/` | API endpoints (auth, applications, hr, admin) |
| `ui/` | the web UI: plain HTML/CSS/JS, served by the API at `/`, one page per role |
| `data/`, `evaluation/data/`, `scripts/` | datasets, evaluation sets, generators and the validator (see `data/README.md`) |

## Who builds what (plug into `app/contracts.py`)
| Owner | Package to create | Contract |
|---|---|---|
| A | `app/ingest/` | `validate_file`, `parse_cv`, `mask_pii` |
| B | `app/scoring/` | `score_candidate` (+ `evaluation/run_ranking.py`, `run_bias.py`) |
| C | `app/rag/` | `answer_policy` (+ ingestion into the `chunks` table, `evaluation/run_rag.py`) |
| D | `app/scheduling/`, `app/agents/` | slot booking (atomic), email, LangGraph orchestrator |

Rules: contracts and models change only through a reviewed PR; every metric becomes a pytest or an evaluation script;
code, comments and messages are in English; never commit `.env` or real personal data.

## Updating an older copy
Extract the update zip over the project folder. If `ui/` still holds files from the old Streamlit frontend, run
`python update.py` (or `update.bat` on Windows) once to delete them; it is optional, the app never imports them.

## Check the real model (free tiers, no card)
```bash
python manage.py llm-check     # one real call through the project's provider layer
```
It prints which provider and model answered, the round-trip time and whether the fallback fired (Groq first, Gemini
automatically on a rate limit or an outage), and exits non-zero when no key is configured or every provider fails.
The answer cache is bypassed for this call on purpose: a cached answer would hide a dead key or an exhausted quota.
`LLM_PROVIDER=fake` (the rule-based sample parser) is for tests and CI only, never for a demo.

## Data pipeline
```bash
python scripts/validate_data.py                         # check all datasets (also part of pytest and CI)
python scripts/build_handbook.py && python scripts/build_qa.py   # handbook.md -> PDF -> qa.json with real page numbers
```
