from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from routers.auth import get_current_user
from models import Users
from database import SessionLocal



def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def superuser_required(
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user_in_db = db.query(Users).filter(Users.id == current_user["id"]).first()
    if not user_in_db or not user_in_db.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have superuser access.",
        )
    return user_in_db  # return full model instead of dict
