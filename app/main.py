import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.db import SessionLocal, init_db
from app.routers import admin, applications, auth, hr, jobs, rag, scheduling


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.check_production()
    init_db()
    if settings.app_env != "test":  # first start: build the search index if it is empty (never fatal)
        try:
            from app.rag.index import ensure_index

            with SessionLocal() as db:
                ensure_index(db)
        except Exception:  # noqa: BLE001
            logging.getLogger("tawzeef").warning("RAG index could not be built at start-up", exc_info=True)
    yield


app = FastAPI(title="TawzeefAI", version="0.1.0", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(hr.router)
app.include_router(admin.router)
app.include_router(jobs.router)
app.include_router(rag.router)
app.include_router(scheduling.router)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok"}
