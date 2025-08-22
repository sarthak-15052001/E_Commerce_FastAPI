import re
from typing import Optional

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    constr,
    field_validator,
    model_validator,
)


class Token(BaseModel):
    access_token: str
    token_type: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LoginRequest(BaseModel):
    email: str
    password: str


class CreateUserRequest(BaseModel):
    username: str
    email: EmailStr  # Email validation
    first_name: str
    last_name: str
    phone_number: str = Field(
        ..., pattern=r"^\+?1?\d{9,15}$"
    )  # Phone number validation
    password: str
    confirm_password: str
    email_verified: Optional[bool] = False

    @field_validator("username")
    def validate_username(username):
        # Only allow alphanumeric characters and underscores, and length between 3-30
        if not re.match(r"^[A-Za-z][A-Za-z0-9_]{2,29}$", username):
            raise ValueError(
                "Username must start with a letter and contain only letters, numbers, or underscores (3-30 characters)."
            )
        return username

    @field_validator("first_name", "last_name")
    def name_must_be_alphabetic(v, info):
        if not re.match(r"^[A-Za-z]+$", v):
            raise ValueError(
                f"{info.field_name.replace('_', ' ').title()} must contain only alphabetic characters."
            )
        return v

    @field_validator("password")
    def validate_password_strength(password):
        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter.")
        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one digit.")
        if not re.search(r"[@$!%*?&]", password):
            raise ValueError(
                "Password must contain at least one special character (@, $, !, %, *, ?, &)."
            )
        return password

    @model_validator(mode="after")
    def check_passwords_match(values):
        if values.password != values.confirm_password:
            raise ValueError("Passwords must match.")
        return values


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    phone_number: str
    is_superuser: Optional[bool] = None

    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    user: UserResponse


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    password: constr(min_length=8)
    confirm_password: constr(min_length=8)


class ChangePasswordSchema(BaseModel):
    current_password: str = Field(..., example="Old Password")
    new_password: str = Field(..., example="New Password")

    @field_validator("new_password")
    def validate_password_strength(value):
        if not re.match(
            r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$",
            value,
        ):
            raise ValueError(
                "Password must be strong (uppercase, lowercase, number, symbol, min 8 characters)"
            )
        return value



class UserProfileResponse(BaseModel):
    id: int
    user_id: int
    address: Optional[str]
    profile_picture: Optional[str]
    city: Optional[str]
    state: str
    zipcode: Optional[int]
    bio: Optional[str]
    user: UserResponse        # nested user info

    class Config:
        from_attributes = True



class AdminProfileUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone_number: Optional[str] = None
    address: Optional[str] = None
    profile_picture: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zipcode: Optional[int] = None
    bio: Optional[str] = None


    def validate_phone_number(self):
        if self.phone_number and len(str(self.phone_number)) != 10:
            raise ValueError("Phone number must be 10 digits.")
        


class AdminDashboardResponse(BaseModel):
    total_category: int
    total_products: int
    total_customers: int
    total_orders: int



class AdminCustomerResponse(BaseModel):
    id: Optional[int]
    username: Optional[str]
    email: Optional[EmailStr]
    first_name: Optional[str]
    last_name: Optional[str]
    phone_number: Optional[str]
    profile: Optional[UserProfileResponse]  # nested profile

    class Config:
        from_attributes = True


class CategoryBase(BaseModel):
    title: str
    category_image: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    title: Optional[str] = None
    category_image: Optional[str] = None


class CategoryResponse(CategoryBase):
    id: int

    class Config:
        from_attributes = True