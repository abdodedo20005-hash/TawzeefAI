from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.contracts import answer_policy
from app.models import User
from app.security import require_role

router = APIRouter(tags=["rag"])


class AskIn(BaseModel):
    question: str
    job_id: str | None = None


@router.post("/policy/ask")
def ask_policy(body: AskIn, user: Annotated[User, Depends(require_role("employee", "hr", "admin"))]):
    return answer_policy(body.question).model_dump(mode="json")


@router.post("/jobs/ask")
def ask_job(body: AskIn, user: Annotated[User, Depends(require_role("candidate", "employee", "hr", "admin"))]):
    return answer_policy(body.question, body.job_id).model_dump(mode="json")
