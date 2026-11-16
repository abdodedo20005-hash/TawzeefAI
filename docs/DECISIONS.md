# Team decisions (one line each; change only by agreement + a PR)

| Topic | Decision |
|---|---|
| Backend / DB / UI | FastAPI, PostgreSQL + pgvector, Streamlit |
| Orchestration | LangGraph (Checkpoint 3), Postgres checkpointer |
| Embeddings | BAAI/bge-m3 (1024 dims) for real runs; `FAKE_EMBEDDINGS=true` in tests/CI |
| LLM provider and model | **TBD: must be decided before Checkpoint 2 modules run on a real model** |
| Jobs | 18 in the catalog: 6 `core` (CVs + ranking cases), 12 `catalog` (retrieval / job-QA only) |
| Scoring | weights 40/20/15/15/10, evidence-aware skill credit (config v2), shortlist threshold tuned on DEV only |
| Ranking case passes | top-1 correct AND Spearman >= 0.8 (see `evaluation/metrics.py`); target 8 of 10 TEST cases |
| Data splits | tune on `dev`, report on `test`; never mix |
| Rejection | never automatic: HR/admin decision + written reason (`app/status.py`) |
| Git | branch per module, Pull Request into `main`, CI must be green, contracts/models change only in their own PR |
| Language | code, comments, docstrings, messages in English |
