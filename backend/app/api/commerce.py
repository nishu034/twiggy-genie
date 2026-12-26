from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.models.entities import User
from app.schemas.schemas import (
    AddToCartRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
    UpdateCartItemRequest,
)
from app.services import commerce_service

router = APIRouter(prefix="/api", tags=["Commerce"])


@router.get("/restaurants")
def list_restaurants(
    city: Optional[str] = Query(default=None),
    cuisine: Optional[str] = Query(default=None),
    diet: Optional[str] = Query(default=None),
    allergens: Optional[str] = Query(default=None, description="Comma-separated allergens to exclude"),
    max_budget: Optional[float] = Query(default=None, gt=0),
    max_eta_minutes: Optional[int] = Query(default=None, gt=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    include_closed: bool = Query(default=True),
    query: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=120),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    allergen_list = [a.strip() for a in allergens.split(",") if a.strip()] if allergens else None
    return commerce_service.search_restaurants(
        db,
        user=user,
        city=city,
        cuisine=cuisine,
        diet=diet,
        allergens=allergen_list,
        max_budget=max_budget,
        max_eta_minutes=max_eta_minutes,
        min_rating=min_rating,
        spice_level=spice_level,
        include_closed=include_closed,
        query=query,
        limit=limit,
    )


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return commerce_service.get_restaurant_menu(db, restaurant_id, user=user)


@router.get("/dishes/{dish_id}")
def get_dish(
    dish_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    return commerce_service.get_dish_detail(db, dish_id, user=user)


# ---------- Cart ----------

@router.get("/cart")
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce_service.serialize_cart(db, user)


@router.post("/cart/items")
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.add_to_cart(
        db,
        user,
        payload.dish_id,
        payload.quantity,
        replace_dish_id=payload.replace_dish_id,
    )


@router.patch("/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.update_cart_item_quantity(db, user, dish_id, payload.quantity)


@router.delete("/cart/items/{dish_id}")
def delete_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.remove_cart_item(db, user, dish_id)


@router.delete("/cart")
def empty_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return commerce_service.clear_cart(db, user)


# ---------- Orders ----------

@router.post("/orders/preview")
def preview_order_endpoint(
    payload: PreviewOrderRequest = PreviewOrderRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.preview_order(
        db,
        user,
        delivery_address=payload.delivery_address,
        explicit_budget=payload.explicit_budget,
    )


@router.post("/orders", status_code=201)
def place_order_endpoint(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.place_order(
        db,
        user,
        payload.confirmation_id,
        high_value_confirmed=payload.high_value_confirmed,
    )


@router.get("/orders")
def list_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"orders": commerce_service.list_user_orders(db, user)}


@router.get("/orders/{order_id}")
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return commerce_service.cancel_order(db, user, order_id)
