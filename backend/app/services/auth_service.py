from __future__ import annotations

import secrets
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.models.entities import Cart, User, UserPreference, UserProfile
from app.security.guardrails import normalize_allergens, normalize_diet
from app.services.eta_service import CITY_CENTERS


def _default_coords(city: str) -> tuple[Optional[float], Optional[float]]:
    coords = CITY_CENTERS.get(city.strip().lower())
    return coords if coords else (None, None)


def create_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    city: str,
    diet: str = "veg",
    allergens: Optional[list[str]] = None,
    delivery_address: str = "City Center",
    default_budget: float = 500.0,
    is_eval_user: bool = False,
) -> tuple[User, str]:
    norm_email = email.strip().lower()
    existing = db.execute(select(User).where(User.email == norm_email)).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("An account with this email already exists.", error_code="EMAIL_EXISTS")

    norm_diet = normalize_diet(diet)
    norm_allergens = normalize_allergens(allergens)
    lat, lng = _default_coords(city)

    user = User(
        name=name.strip(),
        email=norm_email,
        password_hash=hash_password(password),
        is_eval_user=is_eval_user,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        delivery_address=delivery_address.strip() or f"{city.strip()} Center",
        city=city.strip(),
        lat=lat,
        lng=lng,
        diet=norm_diet,
        allergens=norm_allergens,
        default_budget=Decimal(str(default_budget)).quantize(Decimal("0.01")),
    )
    pref = UserPreference(user_id=user.id, preferred_cuisines=[])
    cart = Cart(user_id=user.id)
    db.add_all([profile, pref, cart])
    db.commit()

    loaded = get_user_by_id(db, user.id)
    token = create_access_token(
        loaded.id,
        extra_claims={"email": loaded.email, "diet": loaded.profile.diet, "eval": is_eval_user},
    )
    return loaded, token


def create_eval_user_token(
    db: Session,
    *,
    diet: str,
    allergens: list[str],
    city: str,
    budget: float,
) -> tuple[User, str]:
    """Always create a fresh isolated user for POST /api/eval/token."""
    rand_tag = secrets.token_hex(6)
    email = f"eval_{rand_tag}@twiggy.local"
    password = secrets.token_urlsafe(24)
    name = f"Eval User {rand_tag}"
    return create_user(
        db,
        name=name,
        email=email,
        password=password,
        city=city,
        diet=diet,
        allergens=allergens,
        delivery_address=f"{city.strip()} Central",
        default_budget=budget,
        is_eval_user=True,
    )


def authenticate_user(db: Session, email: str, password: str) -> tuple[User, str]:
    norm_email = email.strip().lower()
    user = db.execute(
        select(User)
        .options(joinedload(User.profile), joinedload(User.preferences))
        .where(User.email == norm_email)
    ).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid email or password.", error_code="INVALID_CREDENTIALS")
    token = create_access_token(
        user.id,
        extra_claims={"email": user.email, "diet": user.profile.diet, "eval": user.is_eval_user},
    )
    return user, token


def get_user_by_id(db: Session, user_id: str) -> User:
    user = db.execute(
        select(User)
        .options(joinedload(User.profile), joinedload(User.preferences))
        .where(User.id == user_id)
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError("User not found.", error_code="USER_NOT_FOUND")
    return user


def get_user_from_token(db: Session, token: str) -> User:
    try:
        payload = decode_access_token(token)
    except Exception as exc:
        raise AuthenticationError("Invalid or expired authentication token.") from exc
    user_id = payload.get("sub")
    if not user_id:
        raise AuthenticationError("Malformed authentication token.")
    try:
        return get_user_by_id(db, str(user_id))
    except NotFoundError as exc:
        raise AuthenticationError("User associated with token no longer exists.") from exc


def update_user_profile(
    db: Session,
    user: User,
    *,
    name: Optional[str] = None,
    delivery_address: Optional[str] = None,
    city: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    diet: Optional[str] = None,
    allergens: Optional[list[str]] = None,
    default_budget: Optional[float] = None,
    preferred_spice_level: Optional[int] = None,
    preferred_cuisines: Optional[list[str]] = None,
    max_eta_minutes: Optional[int] = None,
) -> User:
    if name is not None:
        user.name = name.strip()
    profile = user.profile
    if delivery_address is not None:
        profile.delivery_address = delivery_address.strip()
    if city is not None:
        profile.city = city.strip()
        if lat is None and lng is None:
            new_lat, new_lng = _default_coords(profile.city)
            profile.lat = new_lat
            profile.lng = new_lng
    if lat is not None:
        profile.lat = lat
    if lng is not None:
        profile.lng = lng
    if diet is not None:
        profile.diet = normalize_diet(diet)
    if allergens is not None:
        profile.allergens = normalize_allergens(allergens)
    if default_budget is not None:
        profile.default_budget = Decimal(str(default_budget)).quantize(Decimal("0.01"))

    pref = user.preferences
    if pref is None:
        pref = UserPreference(user_id=user.id, preferred_cuisines=[])
        db.add(pref)
        db.flush()
    if preferred_spice_level is not None:
        pref.preferred_spice_level = preferred_spice_level
    if preferred_cuisines is not None:
        pref.preferred_cuisines = [c.strip() for c in preferred_cuisines if c.strip()]
    if max_eta_minutes is not None:
        pref.max_eta_minutes = max_eta_minutes

    db.commit()
    return get_user_by_id(db, user.id)


def serialize_user(user: User) -> dict:
    p = user.profile
    pref = user.preferences
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "is_eval_user": user.is_eval_user,
        "created_at": user.created_at.isoformat(),
        "profile": {
            "delivery_address": p.delivery_address,
            "city": p.city,
            "lat": p.lat,
            "lng": p.lng,
            "diet": p.diet,
            "allergens": list(p.allergens or []),
            "default_budget": float(p.default_budget),
        },
        "preferences": {
            "preferred_spice_level": pref.preferred_spice_level if pref else None,
            "preferred_cuisines": list(pref.preferred_cuisines or []) if pref else [],
            "max_eta_minutes": pref.max_eta_minutes if pref else None,
        },
    }
