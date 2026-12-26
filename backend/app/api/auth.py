from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.entities import User
from app.schemas.schemas import (
    AuthResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserOut,
)
from app.services.auth_service import (
    authenticate_user,
    create_eval_user_token,
    create_user,
    serialize_user,
    update_user_profile,
)

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user, token = create_user(
        db,
        name=payload.name,
        email=str(payload.email),
        password=payload.password,
        city=payload.city,
        diet=payload.diet,
        allergens=payload.allergens,
        delivery_address=payload.delivery_address,
        default_budget=payload.default_budget,
        is_eval_user=False,
    )
    return {"token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user, token = authenticate_user(db, str(payload.email), payload.password)
    return {"token": token, "token_type": "bearer", "user": serialize_user(user)}


@router.post("/auth/logout")
def logout(_user: User = Depends(get_current_user)):
    # Stateless JWT logout acknowledgement; client discards the bearer token.
    return {"ok": True, "message": "Logged out successfully."}


@router.get("/profile", response_model=UserOut)
def get_profile(user: User = Depends(get_current_user)):
    return serialize_user(user)


@router.put("/profile", response_model=UserOut)
@router.patch("/profile", response_model=UserOut)
def update_profile(
    payload: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    updated = update_user_profile(
        db,
        user,
        name=payload.name,
        delivery_address=payload.delivery_address,
        city=payload.city,
        lat=payload.lat,
        lng=payload.lng,
        diet=payload.diet,
        allergens=payload.allergens,
        default_budget=payload.default_budget,
        preferred_spice_level=payload.preferred_spice_level,
        preferred_cuisines=payload.preferred_cuisines,
        max_eta_minutes=payload.max_eta_minutes,
    )
    return serialize_user(updated)


@router.post("/eval/token", response_model=EvalTokenResponse)
def create_eval_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    """
    Exact automated evaluation endpoint contract:
    POST /api/eval/token -> {"token": "<bearer_jwt>"}
    Creates a fresh, isolated user & profile for each valid request.
    """
    _user, token = create_eval_user_token(
        db,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )
    return {"token": token}
