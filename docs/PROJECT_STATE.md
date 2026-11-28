# Project state (read at the start of every session; the agent appends to the log)

Last refreshed: 2026-11-22. Run `python manage.py status` for the live picture.

## Done
- Checkpoint 0/1: data (18 jobs, 75 CVs, bias set, handbook draft, 50 QA items), foundation (models, JWT/RBAC, audit, status machine,
  LLM wrapper with free chain, embeddings, contracts, Docker, CI, Streamlit shell).
- Module A code: validate, extract (hidden text), injection detector, parse, mask, ingest service, upload endpoint, UI upload.
- Executable specs exist for B, C, D (strict xfail `NOT_YET`): they define the exact work.

## Decisions
- Stack: FastAPI, PostgreSQL + pgvector (SQLite for everyday local work), Streamlit, LangGraph later.
- LLM: free only. `LLM_PROVIDERS=groq,gemini` (Groq gpt-oss-120b first, Gemini 3.8 Flash fallback), `fake` for development and CI.
- Scoring: weights 40/20/15/15/10, evidence-aware credit (config v2). Tune on dev, report on test.
- Local machine: Windows, no Docker yet: SQLite locally; Postgres checks run in GitHub CI.

## Known gaps / risks
- Real LLM never measured yet (no keys configured in this session). Parser quality numbers are missing.
- RAG vector search needs PostgreSQL + pgvector (not available locally without Docker).
- Official delivery repo and presentation template are not known yet.

## Log (newest last; one line per finished task: date, task id, result)
- 2026-11-22: Copilot kit added (AGENTS.md, instructions, prompts, roadmap, status command).
- 2026-11-28: foundation: restored live status command, isolated fake LLM tests, and fixed provider fallback/no-key handling.
- 2026-11-28: F2: added protected HR metrics for status funnel, daily screening volume, and median time-to-hire.
- 2026-11-28: F3: added the HR/Admin Streamlit dashboard with live funnel, KPIs, and screening-volume charts.
- 2026-11-28: F4: added the HR/Admin evaluation page with JSON result selection and Parse/Mask summaries.
- 2026-11-28: F6: verified authentication, role matrix, object-level access, PII masking/audit, upload limits, and secret-safe status reporting.
