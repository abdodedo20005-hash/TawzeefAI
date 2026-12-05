# Changelog

Newest first. Versions follow the app version in `app/main.py`.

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
