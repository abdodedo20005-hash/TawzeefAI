"""Cross-platform task runner (works on Windows without make).  Usage: python manage.py <command>

  up            start PostgreSQL (docker compose)        down        stop everything
  seed          create demo users, jobs, interview slots  api         run the API on :8000
  ui            run the Streamlit UI on :8501              test        run pytest
  data          validate all datasets                      llm-check   test your LLM key with one tiny request                      all-up      docker compose up --build (db + api + ui)
  index         (re)build the RAG search index
  status        show branch, changes, tests, data and roadmap
"""
import subprocess
import sys

CMDS = {
    "up": ["docker", "compose", "up", "-d", "db"],
    "down": ["docker", "compose", "down"],
    "all-up": ["docker", "compose", "up", "--build"],
    "seed": [sys.executable, "-m", "app.seed"],
    "api": [sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"],
    "ui": [sys.executable, "-m", "streamlit", "run", "ui/streamlit_app.py"],
    "test": [sys.executable, "-m", "pytest", "-q"],
    "data": [sys.executable, "scripts/validate_data.py"],
    "llm-check": [sys.executable, "scripts/check_llm.py"],
    "index": [sys.executable, "-m", "app.rag.index"],
    "status": [sys.executable, "scripts/project_status.py"],
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        print(__doc__)
        sys.exit(1)
    sys.exit(subprocess.call(CMDS[sys.argv[1]] + sys.argv[2:]))
