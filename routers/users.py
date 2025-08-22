import re
import uuid
from typing import Annotated

from database import SessionLocal
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from models import BlacklistedToken, Users
from passlib.context import CryptContext
from schemas import (
    ChangePasswordSchema,
    CreateUserRequest,
    ForgotPasswordRequest,
    UserResponse,
)
from sqlalchemy import exc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from utils.custom_response import CustomResponse
from utils.email import send_reset_password_email, send_verification_email

from .auth import get_current_user

# Load .env variables
load_dotenv()


router = APIRouter(prefix="/user", tags=["User API"])

templates = Jinja2Templates(directory="templates")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]

bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_user(db: db_dependency, create_user_request: CreateUserRequest):
    try:
        # Generate email verification token
        email_token = str(uuid.uuid4())

        new_user = Users(
            email=create_user_request.email,
            username=create_user_request.username,
            first_name=create_user_request.first_name,
            last_name=create_user_request.last_name,
            phone_number=create_user_request.phone_number,
            password=bcrypt_context.hash(create_user_request.password),
            email_verified=False,
            email_token=email_token,
        )

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        # Send verification email
        await send_verification_email(new_user, email_token)

        return CustomResponse.success(
            message="User created successfully. Please check your email to verify your account.",
            status_code=status.HTTP_201_CREATED,
        )

    except IntegrityError:
        db.rollback()
        return CustomResponse.error(
            message="Database integrity error: likely duplicate or invalid foreign key.",
            status_code=status.HTTP_409_CONFLICT,
        )

    except exc.SQLAlchemyError as e:
        db.rollback()
        return CustomResponse.error(
            message="Database error occurred.",
            data=str(e),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    except Exception as e:
        db.rollback()
        return CustomResponse.error(
            message="An unexpected error occurred.",
            data=str(e),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


@router.get("/", response_model=UserResponse, status_code=status.HTTP_200_OK)
def get_current_user(user: user_dependency, db: db_dependency):
    if user is None:
        return CustomResponse.error(message="Authentication Failed", status_code=401)

    user_data = db.query(Users).filter(Users.id == user.get("id")).first()
    if user_data is None:
        return CustomResponse.error(message="User not found", status_code=404)

    # Ensure that the username is a string
    if not isinstance(user_data.username, str):
        return CustomResponse.error(
            message="Invalid data type for username", status_code=500
        )

    user_response = UserResponse(
        id=user_data.id,
        username=user_data.username,
        email=user_data.email,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        phone_number=user_data.phone_number,
        email_verified=user_data.email_verified,
        is_superuser=user_data.is_superuser,
    )

    return CustomResponse.success(
        data=user_response.dict(), message="User fetched successfully"
    )


@router.get("/verify-email/{token}")
def verify_email(user: user_dependency, token: str, db: db_dependency):
    user = db.query(Users).filter(Users.email_token == token).first()
    print("user: ", user)

    if not user:
        raise CustomResponse.error(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Invalid verification token.",
        )

    if user.email_verified:
        return CustomResponse.success(
            status_code=status.HTTP_200_OK, message="Email is already verified."
        )

    user.email_verified = True
    db.commit()

    return CustomResponse.success(message="Email verified successfully.")


@router.post("/forgot-password")
async def forgot_password(
    request: ForgotPasswordRequest, db: Session = Depends(get_db)
):
    user = db.query(Users).filter(Users.email == request.email).first()
    if not user:
        return CustomResponse.error(message="No user found with this email")

    if not user.email_verified:
        return CustomResponse.error(message="Please verify your email first.")

    # Generate token (you can customize how you generate and store this)
    email_token = str(uuid.uuid4())

    # Save token to DB or cache (you implement this part)
    user.email_token = email_token
    db.commit()

    await send_reset_password_email(user, email_token)

    return CustomResponse.success(message="Password reset email sent successfully.")


@router.get("/reset-password/{token}", response_class=HTMLResponse)
def reset_password_form(token: str, request: Request):
    return templates.TemplateResponse(
        "reset_password.html", {"request": request, "token": token}
    )


@router.post("/reset-password/{token}", response_class=HTMLResponse)
def reset_password_submit(
    request: Request,
    token: str,
    password: str = Form(...),
    confirm_password: str = Form(...),
    db: Session = Depends(get_db),
):
    if password != confirm_password:
        return templates.TemplateResponse(
            "reset_password.html",
            {"request": request, "token": token, "error": "Passwords do not match."},
        )

    if not re.match(
        r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$",
        password,
    ):
        return templates.TemplateResponse(
            "reset_password.html",
            {
                "request": request,
                "token": token,
                "error": "Password must be strong (upper, lower, number, symbol, 8+ characters).",
            },
        )

    user = db.query(Users).filter(Users.email_token == token).first()
    if not user:
        return templates.TemplateResponse(
            "reset_password.html",
            {"request": request, "token": token, "error": "Invalid or expired token."},
        )

    # Check if new password is same as old password
    if bcrypt_context.verify(password, user.password):
        return templates.TemplateResponse(
            "reset_password.html",
            {
                "request": request,
                "token": token,
                "error": "New password must be different from the old password.",
            },
        )

    user.password = bcrypt_context.hash(password)
    db.commit()

    return HTMLResponse("<h2>Password reset successful. You can now log in.</h2>")


@router.post("/change-password")
def change_password(
    payload: ChangePasswordSchema, user: user_dependency, db: db_dependency
):
    # Fetch full user from DB
    db_user = db.query(Users).filter(Users.id == user["id"]).first()

    if not db_user:
        return CustomResponse.error(
            message="User not found.", status_code=status.HTTP_404_NOT_FOUND
        )

    # Verify current password
    if not bcrypt_context.verify(payload.current_password, db_user.password):
        return CustomResponse.error(
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Prevent setting same password
    if bcrypt_context.verify(payload.new_password, db_user.password):
        return CustomResponse.error(
            message="New password cannot be the same as the current password.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Hash and save new password
    hashed_new_password = bcrypt_context.hash(payload.new_password)
    db_user.password = hashed_new_password
    db.commit()

    return CustomResponse.success(
        message="Password changed successfully.", status_code=status.HTTP_200_OK
    )


@router.post("/logout")
def signout(request: Request, user: user_dependency, db: db_dependency):
    # Extract the Authorization header
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return CustomResponse.error(message="Authorization token missing.")

    # Remove 'Bearer ' prefix
    token_str = auth_header.split(" ")[1]

    # Save the token to blacklist
    db.add(BlacklistedToken(token=token_str))
    db.commit()

    return CustomResponse.success(message="Logged out successfully.")
