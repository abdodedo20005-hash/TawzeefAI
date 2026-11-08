from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_event
from app.db import get_db
from app.models import User
from app.schemas import UserCreate, UserOut
from app.security import hash_password, require_role

router = APIRouter(prefix="/admin", tags=["admin"])
Admin = Annotated[User, Depends(require_role("admin"))]


@router.get("/ping")
def ping(user: Admin):
    return {"ok": True, "role": user.role}


@router.get("/users", response_model=list[UserOut])
def list_users(user: Admin, db: Annotated[Session, Depends(get_db)]):
    return db.scalars(select(User).order_by(User.id)).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, admin: Admin, db: Annotated[Session, Depends(get_db)]):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, full_name=body.full_name, role=body.role, hashed_password=hash_password(body.password))
    db.add(user)
    db.commit()
    log_event(db, action="user_created_by_admin", entity="user", entity_id=user.id, actor=admin,
              details={"role": body.role})
    return user
