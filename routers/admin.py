from typing import Annotated, List, Optional
from database import SessionLocal
from fastapi import APIRouter, Depends, status, Query
from models import UserProfile, Users, Category, Product
from schemas import UserResponse, UserProfileResponse, AdminDashboardResponse, AdminCustomerResponse, CategoryResponse, CategoryCreate, CategoryUpdate
from sqlalchemy.orm import Session, joinedload
from utils.custom_response import CustomResponse
from utils.permissions import superuser_required
from fastapi import Form, File, UploadFile
from typing import Optional
from utils.states import StateEnum


router = APIRouter(prefix="/admin", tags=["Admin API"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]
superuser_dependency = Annotated[dict, Depends(superuser_required)]


@router.get("/profiles", response_model=dict)  # dict because we wrap with CustomResponse
def get_admin_profiles(db: db_dependency, admin: superuser_dependency):
    try:
        # Fetch all superusers, even if they have no profile
        users = (
            db.query(Users)
            .options(joinedload(Users.profile))  # eager load profile if exists
            .filter(Users.is_superuser.is_(True))
            .all()
        )

        if not users:
            return CustomResponse.error(
                status_code=status.HTTP_404_NOT_FOUND,
                message="No superusers found."
            )

        profiles_data = []
        for u in users:
            if u.profile:
                # Profile exists → convert to dict
                profile_data = UserProfileResponse.from_orm(u.profile).dict()
            else:
                # No profile → manually build response dict with null fields
                profile_data = {
                    "id": None,
                    "user_id": u.id,
                    "address": None,
                    "profile_picture": None,
                    "city": None,
                    "state": None,
                    "zipcode": None,
                    "bio": None,
                    "user": UserResponse.from_orm(u).dict()
                }
            profiles_data.append(profile_data)

        return CustomResponse.success(
            message="Profiles retrieved successfully.",
            data=profiles_data
        )

    except Exception as e:
        return CustomResponse.error(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=f"An error occurred while fetching profiles: {str(e)}"
        )


@router.put("/profile", response_model=dict)
def update_admin_profile(
    db: db_dependency,
    admin: superuser_dependency,
    username: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    first_name: Optional[str] = Form(None),
    last_name: Optional[str] = Form(None),
    phone_number: Optional[str] = Form(None),
    address: Optional[str] = Form(None),
    city: Optional[str] = Form(None),
    state: Optional[StateEnum] = Form(None),
    zipcode: Optional[int] = Form(None),
    bio: Optional[str] = Form(None),
    profile_picture: Optional[UploadFile] = File(None),
):
    try:
        # Ensure the user is a superuser
        user = db.query(Users).filter(Users.id == admin.id).first()
        if not user or not user.is_superuser:
            return CustomResponse.error(message="Permission Denied.", status_code=status.HTTP_403_FORBIDDEN)
        
        # Get profile or create if missing
        profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
        if not profile:
            profile = UserProfile(user_id=user.id)
            db.add(profile)

        # Update User fields
        if username is not None:
            user.username = username
        if email is not None:
            user.email = email
        if first_name is not None:
            user.first_name = first_name
        if last_name is not None:
            user.last_name = last_name
        if phone_number is not None:
            if len(str(phone_number)) != 10:
                return CustomResponse.error(
                    message="Phone number must be 10 digits.",
                    status_code=status.HTTP_400_BAD_REQUEST
                )
            user.phone_number = phone_number

        # Update Profile fields
        if address is not None:
            profile.address = address
        if city is not None:
            profile.city = city
        if state is not None:
            profile.state = state.value    # store string from Enum
        if zipcode is not None:
            profile.zipcode = zipcode
        if bio is not None:
            profile.bio = bio

        # Handle profile picture upload
        if profile_picture is not None:
            # Save file or just store filename (depends on your file storage setup)
            file_location = f"uploads/profile/{profile_picture.filename}"
            with open(file_location, "wb") as f:
                f.write(profile_picture.file.read())
            profile.profile_picture = file_location

        db.commit()
        db.refresh(user)
        db.refresh(profile)

        return CustomResponse.success(
            message="Profile updated successfully.",
            data={
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "phone_number": user.phone_number,
                },
                "profile": {
                    "id": profile.id,
                    "address": profile.address,
                    "profile_picture": profile.profile_picture,
                    "city": profile.city,
                    "state": profile.state,
                    "zipcode": profile.zipcode,
                    "bio": profile.bio,
                },
            }
        )

    except Exception as e:
        return CustomResponse.error(
            message=f"An error occurred while updating profile: {str(e)}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
    

@router.get("/dashboard", response_model=dict[str, AdminDashboardResponse])
def get_admin_dashboard(db: db_dependency, admin: superuser_dependency):
    total_category = db.query(Category).count()
    total_products = db.query(Product).count()
    total_customers = db.query(Users).filter(Users.is_superuser.is_(False)).count()
    total_orders = 0

    data = AdminDashboardResponse(
        total_category=total_category,
        total_products=total_products,
        total_customers=total_customers,
        total_orders=total_orders
    )

    print("DEBUG: Data being returned:", data.dict())

    return CustomResponse.success(
        message="Admin dashboard data fetched successfully",
        data=data.dict()
    )


@router.get("/customers", response_model=List[AdminCustomerResponse])
def customers_list(
    db: db_dependency,
    admin: superuser_dependency,
    search: Optional[str] = Query(None, description="Search by name, phone, city, state, bio"),
    ordering: Optional[str] = Query("username", description="Order by field"),
    skip: int = 0,
    limit: int = 10,
):
    """
    List all customers with optional search and ordering.
    Superusers are excluded from results.
    """
    query = (
        db.query(Users)
        .outerjoin(UserProfile)  # LEFT JOIN instead of INNER JOIN
        .options(joinedload(Users.profile))  # load related profile in one go
        .filter(Users.is_superuser.is_(False))
    )

    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            (Users.first_name.ilike(search_pattern)) |
            (Users.phone_number.ilike(search_pattern)) |
            (UserProfile.city.ilike(search_pattern)) |
            (UserProfile.state.ilike(search_pattern)) |
            (UserProfile.bio.ilike(search_pattern))
        )

     # Handle ordering
    if ordering:
        if hasattr(Users, ordering):
            query = query.order_by(getattr(Users, ordering))
        elif hasattr(UserProfile, ordering):
            query = query.order_by(getattr(UserProfile, ordering))

    users = query.offset(skip).limit(limit).all()

    # Flatten User + Profile into AdminCustomerResponse
    return [
        AdminCustomerResponse(
            id=u.id,
            username=u.username,
            email=u.email,
            first_name=u.first_name,
            last_name=u.last_name,
            phone_number=u.phone_number,
            address=u.profile.address if u.profile else None,
            profile_picture=u.profile.profile_picture if u.profile else None,
            city=u.profile.city if u.profile else None,
            state=u.profile.state if u.profile else None,
            zipcode=u.profile.zipcode if u.profile else None,
            bio=u.profile.bio if u.profile else None,
        )
        for u in users
    ]


@router.get("/{user_id}", response_model=AdminCustomerResponse)
def retrieve_customer(
    user_id: int,
    db: db_dependency,
    admin: superuser_dependency,
):
    """
    Retrieve a single customer by ID.
    """
    user = (
    db.query(Users)
    .options(joinedload(Users.profile))  # replace with your relationship name
    .outerjoin(UserProfile)
    .filter(Users.is_superuser.is_(False), Users.id == user_id)
    .first()
)
    if not user:
        return CustomResponse.error(
            status_code=status.HTTP_404_NOT_FOUND,
            message="User not found"
        )
    return AdminCustomerResponse.from_orm(user)


@router.post("/create_category", response_model=CategoryResponse)
def create_categroy(
    db: db_dependency,
    admin: superuser_dependency,
    title: str = Form(...),
    category_image: UploadFile = File(None),
):
    try:
        image_path = None
        if category_image:
            file_location = f"uploads/category/{category_image.filename}"
            with open(file_location, "wb") as f:
                f.write(category_image.file.read())
            image_path = file_location

        new_category = Category(title=title, category_image=image_path)
        db.add(new_category)
        db.commit()
        db.refresh(new_category)
        return CustomResponse.success(
            message="Category created successfully.",
            data=CategoryResponse.from_orm(new_category).dict(),
            status_code=status.HTTP_201_CREATED
        )
    except Exception as e:
        db.rollback()
        return CustomResponse.error(
            message=f"Error creating category: {str(e)}",
            status_code=status.HTTP_400_BAD_REQUEST
        )
    

@router.get("/list_of_categories", response_model=List[CategoryResponse])
def list_categories(
    db: db_dependency,
    admin: superuser_dependency,
    search: Optional[str] = Query(None, description="Search by title."),
    ordering: Optional[str] = Query("title", description="Order by field."),
    skip: int = 0,
    limit: int = 10
):
    try:
        query = db.query(Category)

        if search:
            query = query.filter(Category.title.ilike(f"%{search}%"))

        if hasattr(Category, ordering):
            query = query.order_by(getattr(Category, ordering))

        categories = query.offset(skip).limit(limit).all()

        return CustomResponse.success(
            message="Category entries retrieved successfully.",
            data=[CategoryResponse.from_orm(cat) for cat in categories]
        )
    except Exception as e:
        return CustomResponse.error(
            message=f"Error retrieving categories: {str(e)}"
        )
    

@router.get("/retrieve_category/{category_id}", response_model=CategoryResponse)
def retrieve_category(
    category_id: int,
    db: db_dependency,
    admin: superuser_dependency
):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        return CustomResponse.error(
            message="Category entry not found.",
            status_code=status.HTTP_404_NOT_FOUND
        )
    return CustomResponse.success(
        message="Category entry retrieved successfully.",
        data=CategoryResponse.from_orm(category).dict(),
        status_code=status.HTTP_200_OK
    )


@router.put("/update_category/{category_id}", response_model=CategoryResponse)
def update_category(
    db: db_dependency,
    admin: superuser_dependency,
    category_id: int,
    title: Optional[str] = Form(None),
    category_image: UploadFile = File(None),
):
    
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        return CustomResponse.error(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Category entry not found."
        )

    # update title
    if title is not None:
        category.title = title

    # update category image
    if category_image is not None:
        file_location = f"uploads/category/{category_image.filename}"
        with open(file_location, "wb") as f:
            f.write(category_image.file.read())
        category.category_image = file_location


    db.commit()
    db.refresh(category)
    return CustomResponse.success(
        message="Category entry updated successfully.",
        data=CategoryResponse.from_orm(category).dict()
    )


@router.delete("/delete_category/{category_id}")
def delete_category(
    category_id: int,
    db: db_dependency,
    admin: superuser_dependency
):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        return CustomResponse.error(
            message="Category entry not found.",
            status_code=status.HTTP_404_NOT_FOUND
        )
    db.delete(category)
    db.commit()
    return CustomResponse.success(
        message="Category entry deleted successfully.",
        status_code=status.HTTP_404_NOT_FOUND
    )