import uuid

from database import Base
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship


class Users(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, nullable=False)
    first_name = Column(String)
    last_name = Column(String)
    phone_number = Column(String, nullable=False)
    password = Column(String, nullable=False)
    email_verified = Column(Boolean, default=False)

    # Superuser field
    is_superuser = Column(Boolean, default=False)
    email_token = Column(String, nullable=True)

    # Relationship with User Profile model
    profile = relationship("UserProfile", back_populates="user", uselist=False)

    products = relationship("Product", back_populates="user")


STATE_CHOICES = (
    "Andaman & Nicobar Islands",
    "Andhra Pradesh",
    "Arunachal Pradesh",
    "Assam",
    "Bihar",
    "Chandigarh",
    "Chhattisgarh",
    "Dadra & Nagar Haveli",
    "Daman & Diu",
    "Delhi",
    "Goa",
    "Gujarat",
    "Haryana",
    "Himachal Pradesh",
    "Jammu & Kashmir",
    "Jharkhand",
    "Karnataka",
    "Kerala",
    "Lakshadweep",
    "Madhya Pradesh",
    "Maharashtra",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Nagaland",
    "Odisha",
    "Puducherry",
    "Punjab",
    "Rajasthan",
    "Sikkim",
    "Tamil Nadu",
    "Telangana",
    "Tripura",
    "Uttarakhand",
    "Uttar Pradesh",
    "West Bengal",
)


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )  # unique=True on user_id enforces one-to-one behavior.
    address = Column(String(100), nullable=True)
    profile_picture = Column(String(255), nullable=True)  # Store file path/URL
    city = Column(String(20), nullable=True)
    state = Column(String(50), nullable=False)  # Or use ENUM for validation
    zipcode = Column(Integer, nullable=True)
    bio = Column(String(100), nullable=True)

    # Relationship with User model
    user = relationship("Users", back_populates="profile")


class BlacklistedToken(Base):
    __tablename__ = "blacklisted_tokens"

    token_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, unique=True
    )
    token = Column(String, primary_key=True, index=True)

    def __repr__(self):
        return f"<BlacklistedToken(token={self.token})>"



class Category(Base):
    __tablename__="categories"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), nullable=False)
    category_image = Column(String(255), nullable=True)


    # Relationship with product
    products = relationship("Product", back_populates="category")

    def __repr__(self):
        return f"<Categroy(title='{self.title}')>"
    

class Product(Base):
    __tablename__="products"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), nullable=False)
    selling_price = Column(Float, nullable=False)
    discounted_price = Column(Float, nullable=False)
    description = Column(String, nullable=False)
    product_image = Column(String(255), nullable=True)

    # Foreign Keys
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)

    # Relationships
    user = relationship("Users", back_populates="products")
    category = relationship("Category", back_populates="products")


    def __repr__(self):
        return f"<Product(title='{self.title}', brand='{self.brand}')>"