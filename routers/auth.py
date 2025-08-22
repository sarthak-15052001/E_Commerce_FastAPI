import os
from datetime import datetime, timedelta
from typing import Annotated

import jwt
from database import SessionLocal
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from jwt import ExpiredSignatureError
from models import BlacklistedToken, Users
from passlib.context import CryptContext
from schemas import LoginRequest, LoginResponse, RefreshTokenRequest, Token
from sqlalchemy.orm import Session
from utils.custom_response import CustomResponse

# Load .env variables
load_dotenv()


basic_token_auth = HTTPBearer()

router = APIRouter(prefix="/auth", tags=["Token API"])

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))

REFRESH_SECRET_KEY = os.getenv("REFRESH_SECRET_KEY")
REFRESH_ALGORITHM = os.getenv("REFRESH_ALGORITHM")
REFRESH_TOKEN_EXPIRE_MINUTES = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES"))


bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password, hashed_password):
    return bcrypt_context.verify(plain_password, hashed_password)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]


def authenticate_user(email: str, password: str, db):
    user = db.query(Users).filter(Users.email == email).first()
    if not user:
        return None
    if not bcrypt_context.verify(password, user.password):
        return None
    return user


def create_access_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expires = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expires})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(data: dict, expires_delta: timedelta):
    to_encode = data.copy()
    expires = datetime.utcnow() + expires_delta
    to_encode.update({"exp": expires})
    return jwt.encode(to_encode, REFRESH_SECRET_KEY, algorithm=REFRESH_ALGORITHM)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(basic_token_auth)],
    db: Session = Depends(get_db),
):
    token = (
        credentials.credentials
    )  # This line extracts the token from the provided credentials.

    # Check if token is blacklisted
    blacklisted = db.query(BlacklistedToken).filter_by(token=token).first()
    if blacklisted:
        return CustomResponse.error(
            status_code=status.HTTP_401_UNAUTHORIZED,
            message="Token has been blacklisted.",
        )

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        user_id: int = payload.get("id")
        is_superuser = payload.get("is_superuser")

        if email is None or user_id is None:
            return CustomResponse.error(
                status_code=status.HTTP_401_UNAUTHORIZED,
                message="Could not validate user.",
            )
        return {"email": email, "id": user_id, "is_superuser": is_superuser}
    except ExpiredSignatureError:
        return CustomResponse.error(
            status_code=status.HTTP_401_UNAUTHORIZED, message="Token has expired"
        )
    except JWTError:
        return CustomResponse.error(
            status_code=status.HTTP_401_UNAUTHORIZED, message="Could not validate user."
        )


@router.post("/token", response_model=LoginResponse)
async def login_for_access_token(db: db_dependency, login_request: LoginRequest):
    user = authenticate_user(login_request.email, login_request.password, db)

    if not user:
        return CustomResponse.error(
            status_code=400, message="Invalid email or password. Please try again."
        )

    if not user.email_verified:
        return CustomResponse.error(
            status_code=400,
            message="Email is not verified. Please verify your email to log in.",
        )

    access_token = create_access_token(
        {"sub": user.email, "id": user.id},
        timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    refresh_token = create_refresh_token(
        {"sub": user.email, "id": user.id},
        timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "phone_number": user.phone_number,
            "is_superuser": user.is_superuser,
        },
    }


@router.post("/refresh", response_model=Token)
async def refresh_access_token(refresh_token_request: RefreshTokenRequest):
    try:
        payload = jwt.decode(
            refresh_token_request.refresh_token,
            REFRESH_SECRET_KEY,
            algorithms=[REFRESH_ALGORITHM],
        )
        email: str = payload.get("sub")
        user_id: int = payload.get("id")
        if email is None or user_id is None:
            return CustomResponse.error(
                status_code=status.HTTP_401_UNAUTHORIZED,
                message="Could not validate refresh token.",
            )
        new_access_token = create_access_token(
            {"sub": email, "id": user_id},
            timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        return {"access_token": new_access_token, "token_type": "bearer"}
    except ExpiredSignatureError:
        return CustomResponse.error(
            status_code=status.HTTP_401_UNAUTHORIZED,
            message="Refresh token has expired.",
        )
    except JWTError:
        return CustomResponse.error(
            status_code=status.HTTP_401_UNAUTHORIZED,
            message="Could not validate refresh token.",
        )