from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from fastapi.security import OAuth2PasswordRequestForm

from app.core.dependencies import get_current_user

from app.database.database import get_db

from app.models.user import User
from app.models.face_embedding import FaceEmbedding
from app.models.verification_log import VerificationLog

from app.schemas.user import (
    AuthResponse,
    UserCreate,
    UserLogin,
    UserResponse
)

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token
)

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.get("/")
def get_users():
    return {
        "message": "Users endpoint working"
    }


@router.post(
    "/register",
    response_model=AuthResponse
)
def register_user(
    user: UserCreate,
    db: Session = Depends(get_db)
):

    existing_email = (
        db.query(User)
        .filter(User.email == user.email)
        .first()
    )

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    existing_username = (
        db.query(User)
        .filter(User.username == user.username)
        .first()
    )

    if existing_username:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )

    new_user = User(
        email=user.email,
        username=user.username,
        hashed_password=hash_password(
            user.password
        )
    )

    db.add(new_user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Email or username already exists"
        )

    db.refresh(new_user)

    token = create_access_token(
        {
            "sub": new_user.email
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": new_user
    }


def authenticate_user(
    email: str,
    password: str,
    db: Session = Depends(get_db)
):
    db_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if not db_user:
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    if not verify_password(
        password,
        db_user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials"
        )

    return db_user


def build_auth_response(user: User):
    token = create_access_token(
        {
            "sub": user.email
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user
    }


@router.post(
    "/login",
    response_model=AuthResponse
)
def login_user(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):

    db_user = authenticate_user(
        credentials.email,
        credentials.password,
        db
    )

    return build_auth_response(db_user)


@router.post(
    "/token",
    response_model=AuthResponse
)
def login_with_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    db_user = authenticate_user(
        form_data.username,
        form_data.password,
        db
    )

    return build_auth_response(db_user)


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user)
):

    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username
    }


@router.get("/profile")
def profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    enrolled_face = (
        db.query(FaceEmbedding)
        .filter(
            FaceEmbedding.user_id == current_user.id
        )
        .first()
    )

    total = (
        db.query(VerificationLog)
        .filter(
            VerificationLog.user_id == current_user.id
        )
        .count()
    )

    success = (
        db.query(VerificationLog)
        .filter(
            VerificationLog.user_id == current_user.id,
            VerificationLog.verified == True
        )
        .count()
    )

    failed = total - success

    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username,
        "created_at": current_user.created_at,
        "face_enrolled": enrolled_face is not None,
        "total_verifications": total,
        "successful_verifications": success,
        "failed_verifications": failed
    }
