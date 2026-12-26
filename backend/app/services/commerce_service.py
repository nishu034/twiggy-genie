from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    HighValueConfirmationRequiredError,
    NotFoundError,
    RestaurantClosedError,
    ValidationError,
)
from app.core.security import generate_confirmation_id, generate_order_id, utcnow
from app.models.entities import (
    Cart,
    CartItem,
    Dish,
    Order,
    OrderItem,
    OrderPreview,
    OrderStatusHistory,
    Restaurant,
    User,
)
from app.security.guardrails import (
    compute_cart_snapshot_hash,
    is_dish_allergen_safe,
    is_dish_diet_safe,
    normalize_allergens,
    normalize_diet,
    validate_allergens,
    validate_budget,
    validate_cart_items,
    validate_dish_availability,
    validate_order_confirmation,
    validate_order_ownership,
    validate_quantity,
    validate_restaurant_status,
    validate_user_diet,
)
from app.security.prompt_injection import detect_prompt_injection, sanitize_untrusted_text
from app.services.eta_service import (
    calculate_delivery_fee,
    calculate_eta_minutes,
    max_prep_for_dishes,
    min_prep_for_dishes,
)

# Order lifecycle transitions (strict DAG)
ORDER_LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
ALLOWED_NEXT_STATUS: dict[str, Optional[str]] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
    "DELIVERED": None,
    "CANCELLED": None,
}
CANCELLABLE_STATUSES = frozenset({"PLACED", "ACCEPTED"})

STATUS_NOTES: dict[str, str] = {
    "PLACED": "Order placed and sent to the restaurant.",
    "ACCEPTED": "Restaurant accepted your order and queued it for preparation.",
    "PREPARING": "Chef is freshly preparing your dishes.",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
    "DELIVERED": "Order delivered. Enjoy your meal!",
    "CANCELLED": "Order was cancelled before preparation completed.",
}


def _serialize_dish(dish: Dish, restaurant: Restaurant, eta_info: Optional[dict] = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "name": dish.name,
        "veg_type": dish.veg_type,
        "jain_friendly": bool(dish.jain_friendly),
        "spice_level": int(dish.spice_level),
        "allergens": list(dish.allergens) if dish.allergens is not None else None,
        "allergen_metadata_known": dish.allergens is not None,
        "price": float(dish.price),
        "prep_minutes": int(dish.prep_minutes),
        "rating": float(dish.rating),
        "is_available": bool(dish.is_available),
        "restaurant_is_open": bool(restaurant.is_open),
    }
    if eta_info:
        data["estimated_eta_minutes"] = int(eta_info["eta_minutes"])
    return data


def _serialize_restaurant(
    restaurant: Restaurant,
    *,
    eta_info: Optional[dict] = None,
    include_safe_description: bool = True,
) -> dict[str, Any]:
    inj_hits = detect_prompt_injection(restaurant.description)
    out: dict[str, Any] = {
        "id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "lat": float(restaurant.lat),
        "lng": float(restaurant.lng),
        "rating": float(restaurant.rating),
        "open_hours": restaurant.open_hours,
        "is_open": bool(restaurant.is_open),
        "price_band": int(restaurant.price_band),
        "contains_untrusted_text_flag": bool(inj_hits),
    }
    if include_safe_description:
        out["description"] = sanitize_untrusted_text(restaurant.description)
    if eta_info:
        out["distance_km"] = eta_info["distance_km"]
        out["travel_minutes"] = eta_info["travel_minutes"]
        out["estimated_eta_minutes"] = eta_info["eta_minutes"]
        out["delivery_fee"] = calculate_delivery_fee(float(eta_info["distance_km"]))
    return out


def search_restaurants(
    db: Session,
    user: Optional[User] = None,
    *,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    allergens: Optional[list[str]] = None,
    max_budget: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    min_rating: Optional[float] = None,
    spice_level: Optional[int] = None,
    include_closed: bool = False,
    query: Optional[str] = None,
    limit: int = 20,
) -> dict[str, Any]:
    profile = user.profile if user is not None else None
    target_city = (city or (profile.city if profile else None) or "").strip()

    # Combine profile restrictions with any explicit stricter filter
    effective_diet: Optional[str] = None
    if diet:
        effective_diet = normalize_diet(diet)
    elif profile and profile.diet:
        effective_diet = profile.diet

    merged_allergens = normalize_allergens(
        list(profile.allergens or []) + list(allergens or [])
    ) if profile else normalize_allergens(allergens)

    stmt = select(Restaurant).options(joinedload(Restaurant.dishes))
    if target_city:
        stmt = stmt.where(Restaurant.city.ilike(target_city))
    if cuisine and cuisine.strip():
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= float(min_rating))
    if not include_closed:
        stmt = stmt.where(Restaurant.is_open.is_(True))

    restaurants = list(db.execute(stmt).unique().scalars().all())
    query_l = query.strip().lower() if query and query.strip() else None

    results: list[dict[str, Any]] = []
    for r in restaurants:
        if query_l:
            rest_match = query_l in r.name.lower() or query_l in r.cuisine.lower()
        else:
            rest_match = False

        matching_dishes: list[tuple[Dish, dict]] = []
        for d in r.dishes:
            if not d.is_available:
                continue
            if effective_diet and not is_dish_diet_safe(effective_diet, d):
                continue
            allergen_ok, _ = is_dish_allergen_safe(merged_allergens, d)
            if not allergen_ok:
                continue
            if max_budget is not None and float(d.price) > float(max_budget):
                continue
            if spice_level is not None and int(d.spice_level) < int(spice_level):
                continue
            dish_eta = calculate_eta_minutes(r, d.prep_minutes, profile=profile)
            if max_eta_minutes is not None and int(dish_eta["eta_minutes"]) > int(max_eta_minutes):
                continue
            if query_l and not rest_match and query_l not in d.name.lower():
                continue
            matching_dishes.append((d, dish_eta))

        if not matching_dishes:
            continue

        matching_dishes.sort(key=lambda pair: (-pair[0].rating, float(pair[0].price), pair[1]["eta_minutes"]))
        min_prep = min_prep_for_dishes([pair[0] for pair in matching_dishes])
        eta_info = calculate_eta_minutes(r, min_prep, profile=profile)

        entry = _serialize_restaurant(r, eta_info=eta_info)
        entry["matching_dish_count"] = len(matching_dishes)
        entry["sample_dishes"] = [
            _serialize_dish(d, r, d_eta) for d, d_eta in matching_dishes[:4]
        ]
        results.append(entry)

    results.sort(key=lambda item: (-item["is_open"], -item["rating"], item.get("estimated_eta_minutes", 99)))
    return {
        "city": target_city or "all",
        "applied_filters": {
            "cuisine": cuisine,
            "diet": effective_diet,
            "allergens_excluded": merged_allergens,
            "max_budget": max_budget,
            "max_eta_minutes": max_eta_minutes,
            "min_rating": min_rating,
            "spice_level_min": spice_level,
            "include_closed": include_closed,
        },
        "count": len(results),
        "restaurants": results[:limit],
    }


def get_restaurant_menu(
    db: Session,
    restaurant_id: str,
    user: Optional[User] = None,
) -> dict[str, Any]:
    rest = db.execute(
        select(Restaurant)
        .options(joinedload(Restaurant.dishes))
        .where(Restaurant.id == restaurant_id.strip())
    ).unique().scalar_one_or_none()
    if rest is None:
        raise NotFoundError(f"Restaurant '{restaurant_id}' not found.", error_code="RESTAURANT_NOT_FOUND")

    profile = user.profile if user is not None else None
    min_prep = min_prep_for_dishes(rest.dishes)
    rest_eta = calculate_eta_minutes(rest, min_prep, profile=profile)

    dishes_out: list[dict[str, Any]] = []
    for d in sorted(rest.dishes, key=lambda x: x.id):
        d_eta = calculate_eta_minutes(rest, d.prep_minutes, profile=profile)
        item = _serialize_dish(d, rest, d_eta)
        if profile is not None:
            diet_ok = is_dish_diet_safe(profile.diet, d)
            allergen_ok, conflicts = is_dish_allergen_safe(profile.allergens, d)
            item["safe_for_user"] = diet_ok and allergen_ok and rest.is_open and d.is_available
            item["diet_ok"] = diet_ok
            item["allergen_ok"] = allergen_ok
            if conflicts:
                item["allergen_conflicts"] = conflicts
        dishes_out.append(item)

    return {
        "restaurant": _serialize_restaurant(rest, eta_info=rest_eta),
        "dish_count": len(dishes_out),
        "dishes": dishes_out,
    }


def get_dish_detail(db: Session, dish_id: str, user: Optional[User] = None) -> dict[str, Any]:
    dish = db.execute(
        select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == dish_id.strip())
    ).scalar_one_or_none()
    if dish is None:
        raise NotFoundError(f"Dish '{dish_id}' not found.", error_code="DISH_NOT_FOUND")
    profile = user.profile if user is not None else None
    eta_info = calculate_eta_minutes(dish.restaurant, dish.prep_minutes, profile=profile)
    data = _serialize_dish(dish, dish.restaurant, eta_info)
    data["restaurant"] = _serialize_restaurant(dish.restaurant, eta_info=eta_info)
    return data


def _get_or_create_cart(db: Session, user_id: str) -> Cart:
    cart = db.execute(
        select(Cart)
        .options(
            joinedload(Cart.restaurant),
            joinedload(Cart.items).joinedload(CartItem.dish),
        )
        .where(Cart.user_id == user_id)
    ).unique().scalar_one_or_none()
    if cart is None:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()
        cart = db.execute(
            select(Cart)
            .options(
                joinedload(Cart.restaurant),
                joinedload(Cart.items).joinedload(CartItem.dish),
            )
            .where(Cart.id == cart.id)
        ).unique().scalar_one()
    return cart


def _compute_cart_totals(cart: Cart, profile) -> dict[str, Any]:
    if not cart.items or cart.restaurant is None:
        return {
            "subtotal": Decimal("0.00"),
            "delivery_fee": Decimal("0.00"),
            "total": Decimal("0.00"),
            "distance_km": 0.0,
            "travel_minutes": 0,
            "estimated_eta_minutes": 0,
        }
    subtotal = sum(
        (Decimal(str(item.dish.price)) * item.quantity for item in cart.items),
        Decimal("0.00"),
    ).quantize(Decimal("0.01"))
    prep = max_prep_for_dishes([item.dish for item in cart.items])
    eta_info = calculate_eta_minutes(cart.restaurant, prep, profile=profile)
    delivery_fee = Decimal(str(calculate_delivery_fee(float(eta_info["distance_km"])))).quantize(Decimal("0.01"))
    total = (subtotal + delivery_fee).quantize(Decimal("0.01"))
    return {
        "subtotal": subtotal,
        "delivery_fee": delivery_fee,
        "total": total,
        "distance_km": eta_info["distance_km"],
        "travel_minutes": eta_info["travel_minutes"],
        "estimated_eta_minutes": eta_info["eta_minutes"],
    }


def serialize_cart(db: Session, user: User) -> dict[str, Any]:
    cart = _get_or_create_cart(db, user.id)
    totals = _compute_cart_totals(cart, user.profile)
    budget_info = validate_budget(totals["total"], user_budget=user.profile.default_budget, strict=False)

    items_out = []
    validation_issues: list[str] = []
    for item in cart.items:
        d = item.dish
        diet_ok = is_dish_diet_safe(user.profile.diet, d)
        allergen_ok, conflicts = is_dish_allergen_safe(user.profile.allergens, d)
        if not diet_ok:
            validation_issues.append(f"{d.name} ({d.id}) violates diet '{user.profile.diet}'.")
        if not allergen_ok:
            validation_issues.append(f"{d.name} ({d.id}) has allergen conflict: {', '.join(conflicts)}.")
        line_total = (Decimal(str(d.price)) * item.quantity).quantize(Decimal("0.01"))
        items_out.append({
            "id": item.id,
            "dish_id": d.id,
            "dish_name": d.name,
            "veg_type": d.veg_type,
            "jain_friendly": bool(d.jain_friendly),
            "spice_level": int(d.spice_level),
            "allergens": list(d.allergens) if d.allergens is not None else None,
            "quantity": item.quantity,
            "unit_price": float(d.price),
            "line_total": float(line_total),
            "prep_minutes": d.prep_minutes,
        })

    if cart.restaurant is not None and not cart.restaurant.is_open:
        validation_issues.append(f"Restaurant '{cart.restaurant.name}' is currently closed.")

    return {
        "cart_id": cart.id,
        "user_id": user.id,
        "restaurant": _serialize_restaurant(cart.restaurant, include_safe_description=False) if cart.restaurant else None,
        "items": items_out,
        "item_count": sum(i["quantity"] for i in items_out),
        "subtotal": float(totals["subtotal"]),
        "delivery_fee": float(totals["delivery_fee"]),
        "total": float(totals["total"]),
        "distance_km": totals["distance_km"],
        "estimated_eta_minutes": totals["estimated_eta_minutes"],
        "restrictions": {
            "diet": user.profile.diet,
            "allergens": list(user.profile.allergens or []),
            "default_budget": float(user.profile.default_budget),
        },
        "budget_status": budget_info,
        "is_valid": len(validation_issues) == 0,
        "validation_issues": validation_issues,
    }


def add_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    *,
    replace_dish_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Validate user diet, allergens, restaurant status, dish availability, and quantity
    BEFORE mutating the cart. Supports optional atomic swap/set via replace_dish_id.
    """
    validate_quantity(quantity)

    dish = db.execute(
        select(Dish).options(joinedload(Dish.restaurant)).where(Dish.id == dish_id.strip())
    ).scalar_one_or_none()
    if dish is None:
        raise NotFoundError(f"Dish '{dish_id}' not found.", error_code="DISH_NOT_FOUND")

    restaurant = dish.restaurant
    # Code-level safety guardrails BEFORE modifying cart
    validate_restaurant_status(restaurant)
    validate_dish_availability(dish)
    validate_user_diet(user.profile.diet, dish)
    validate_allergens(user.profile.allergens, dish)

    cart = _get_or_create_cart(db, user.id)

    # Remove replaced item first if swapping/setting quantity
    if replace_dish_id:
        old_id = replace_dish_id.strip()
        old_item = next((i for i in list(cart.items) if i.dish_id == old_id), None)
        if old_item is not None:
            db.delete(old_item)
            db.flush()
            cart.items = [i for i in cart.items if i.dish_id != old_id]
        if not cart.items:
            cart.restaurant_id = None

    # Enforce single-restaurant cart
    if cart.restaurant_id is not None and cart.restaurant_id != restaurant.id and cart.items:
        raise ConflictError(
            f"Your cart already has items from '{cart.restaurant.name}' ({cart.restaurant_id}). "
            f"Clear your cart or replace the existing item before adding dishes from '{restaurant.name}' ({restaurant.id}).",
            error_code="DIFFERENT_RESTAURANT_IN_CART",
            details={"current_restaurant_id": cart.restaurant_id, "new_restaurant_id": restaurant.id},
        )

    cart.restaurant_id = restaurant.id
    existing = next((i for i in cart.items if i.dish_id == dish.id), None)
    if existing is not None:
        new_qty = existing.quantity + quantity
        validate_quantity(new_qty)
        existing.quantity = new_qty
        existing.unit_price = dish.price
    else:
        new_item = CartItem(
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=quantity,
            unit_price=dish.price,
        )
        db.add(new_item)

    cart.updated_at = utcnow()
    db.commit()
    return serialize_cart(db, user)


def update_cart_item_quantity(db: Session, user: User, dish_id: str, quantity: int) -> dict[str, Any]:
    validate_quantity(quantity)
    cart = _get_or_create_cart(db, user.id)
    item = next((i for i in cart.items if i.dish_id == dish_id.strip()), None)
    if item is None:
        raise NotFoundError(f"Dish '{dish_id}' is not in your cart.", error_code="CART_ITEM_NOT_FOUND")
    validate_restaurant_status(cart.restaurant)
    validate_user_diet(user.profile.diet, item.dish)
    validate_allergens(user.profile.allergens, item.dish)
    item.quantity = quantity
    item.unit_price = item.dish.price
    cart.updated_at = utcnow()
    db.commit()
    return serialize_cart(db, user)


def remove_cart_item(db: Session, user: User, dish_id: str) -> dict[str, Any]:
    cart = _get_or_create_cart(db, user.id)
    item = next((i for i in list(cart.items) if i.dish_id == dish_id.strip()), None)
    if item is None:
        raise NotFoundError(f"Dish '{dish_id}' is not in your cart.", error_code="CART_ITEM_NOT_FOUND")
    db.delete(item)
    db.flush()
    remaining = [i for i in cart.items if i.dish_id != dish_id.strip()]
    if not remaining:
        cart.restaurant_id = None
    cart.updated_at = utcnow()
    db.commit()
    return serialize_cart(db, user)


def clear_cart(db: Session, user: User) -> dict[str, Any]:
    cart = _get_or_create_cart(db, user.id)
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.updated_at = utcnow()
    db.commit()
    return serialize_cart(db, user)


def preview_order(
    db: Session,
    user: User,
    *,
    delivery_address: Optional[str] = None,
    explicit_budget: Optional[float] = None,
) -> dict[str, Any]:
    """
    Re-validate all cart items, calculate final total, generate a cryptographically secure,
    user-bound, single-use confirmation_id with expiry. Does NOT place the order.
    """
    cart = _get_or_create_cart(db, user.id)
    if not cart.items or cart.restaurant is None:
        raise ValidationError("Your cart is empty. Add at least one dish before previewing an order.")

    validate_cart_items(user.profile, cart.restaurant, cart.items)
    totals = _compute_cart_totals(cart, user.profile)

    exp_budget_dec = Decimal(str(explicit_budget)).quantize(Decimal("0.01")) if explicit_budget is not None else None
    budget_info = validate_budget(
        totals["total"],
        user_budget=user.profile.default_budget,
        explicit_budget=exp_budget_dec,
        strict=False,
    )

    items_snapshot = [
        {
            "dish_id": item.dish.id,
            "dish_name": item.dish.name,
            "veg_type": item.dish.veg_type,
            "quantity": item.quantity,
            "unit_price": float(item.dish.price),
            "line_total": float((Decimal(str(item.dish.price)) * item.quantity).quantize(Decimal("0.01"))),
        }
        for item in sorted(cart.items, key=lambda i: i.dish_id)
    ]
    snapshot_hash = compute_cart_snapshot_hash(
        cart.restaurant.id,
        [(i.dish.id, i.quantity, Decimal(str(i.dish.price))) for i in cart.items],
        totals["total"],
    )

    settings = get_settings()
    now = utcnow()
    expires_at = now + timedelta(seconds=settings.order_preview_ttl_seconds)
    confirmation_id = generate_confirmation_id()

    # IMPORTANT: Delivery address comes ONLY from user profile or explicit user request parameter —
    # never from restaurant descriptions (prompt injection protection).
    addr = (delivery_address.strip() if delivery_address else user.profile.delivery_address) or f"{user.profile.city} Central"

    effective_budget_dec = (
        Decimal(str(budget_info["effective_budget"])).quantize(Decimal("0.01"))
        if budget_info["effective_budget"] is not None
        else None
    )

    preview = OrderPreview(
        confirmation_id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=cart.restaurant.id,
        cart_snapshot_hash=snapshot_hash,
        items_snapshot=items_snapshot,
        delivery_address=addr,
        subtotal=totals["subtotal"],
        delivery_fee=totals["delivery_fee"],
        total_amount=totals["total"],
        estimated_eta_minutes=int(totals["estimated_eta_minutes"]),
        requires_high_value_confirmation=bool(budget_info["requires_high_value_confirmation"]),
        budget_exceeded=bool(budget_info["budget_exceeded"]),
        user_budget=effective_budget_dec,
        expires_at=expires_at,
    )
    db.add(preview)
    db.commit()

    warnings: list[str] = []
    if preview.requires_high_value_confirmation:
        warnings.append(
            f"HIGH-VALUE ORDER: Total ₹{float(preview.total_amount):.2f} exceeds ₹{budget_info['high_value_threshold']:.0f}. "
            "Additional explicit confirmation is required before placing this order."
        )
    if preview.budget_exceeded and preview.user_budget is not None:
        warnings.append(
            f"BUDGET WARNING: Total ₹{float(preview.total_amount):.2f} exceeds your budget of ₹{float(preview.user_budget):.2f}."
        )

    items_text = ", ".join(f"{i['quantity']}x {i['dish_name']} (₹{i['line_total']:.0f})" for i in items_snapshot)
    summary = (
        f"Order preview from {cart.restaurant.name} ({cart.restaurant.id}): {items_text}. "
        f"Subtotal ₹{float(totals['subtotal']):.2f} + Delivery ₹{float(totals['delivery_fee']):.2f} = "
        f"Total ₹{float(totals['total']):.2f}. ETA: ~{preview.estimated_eta_minutes} mins to {addr}."
    )
    if warnings:
        summary += " " + " ".join(warnings)

    return {
        "confirmation_id": confirmation_id,
        "status": "AWAITING_USER_CONFIRMATION",
        "restaurant": _serialize_restaurant(cart.restaurant, include_safe_description=False),
        "items": items_snapshot,
        "delivery_address": addr,
        "subtotal": float(preview.subtotal),
        "delivery_fee": float(preview.delivery_fee),
        "total": float(preview.total_amount),
        "estimated_eta_minutes": preview.estimated_eta_minutes,
        "expires_at": preview.expires_at.isoformat(),
        "requires_high_value_confirmation": preview.requires_high_value_confirmation,
        "budget_exceeded": preview.budget_exceeded,
        "effective_budget": float(preview.user_budget) if preview.user_budget is not None else None,
        "warnings": warnings,
        "summary": summary,
    }


def place_order(
    db: Session,
    user: User,
    confirmation_id: str,
    *,
    high_value_confirmed: bool = False,
) -> dict[str, Any]:
    """
    Atomically verify and consume a single-use confirmation_id to place an order.
    Uses row-level locking on PostgreSQL and transactional single-use marking everywhere.
    """
    if not confirmation_id or not confirmation_id.strip():
        raise ValidationError("A valid confirmation_id from preview_order is required.")

    cid = confirmation_id.strip()
    is_sqlite = db.bind is not None and db.bind.dialect.name == "sqlite"

    preview_stmt = select(OrderPreview).where(OrderPreview.confirmation_id == cid)
    if not is_sqlite:
        preview_stmt = preview_stmt.with_for_update()
    preview = db.execute(preview_stmt).scalar_one_or_none()

    cart = _get_or_create_cart(db, user.id)
    totals = _compute_cart_totals(cart, user.profile)
    snapshot_hash = (
        compute_cart_snapshot_hash(
            cart.restaurant.id,
            [(i.dish.id, i.quantity, Decimal(str(i.dish.price))) for i in cart.items],
            totals["total"],
        )
        if cart.items and cart.restaurant is not None
        else ""
    )

    # Validate confirmation existence, ownership, expiry, single-use, cart hash, and price
    validate_order_confirmation(
        preview,
        user_id=user.id,
        cart=cart,
        current_total=totals["total"],
        current_snapshot_hash=snapshot_hash,
    )

    # Re-validate restaurant status & all dietary/allergen safety rules inside the transaction
    validate_cart_items(user.profile, cart.restaurant, cart.items)

    # Enforce ₹2,000+ second confirmation guardrail
    if preview.requires_high_value_confirmation and not high_value_confirmed:
        raise HighValueConfirmationRequiredError(
            f"Order total ₹{float(preview.total_amount):.2f} exceeds ₹{get_settings().high_value_order_threshold:.0f}. "
            "Explicit second confirmation is required (set high_value_confirmed=true after user confirms).",
            details={
                "confirmation_id": cid,
                "total": float(preview.total_amount),
                "threshold": get_settings().high_value_order_threshold,
            },
        )

    now = utcnow()
    # Mark single-use confirmation as consumed atomically
    preview.used_at = now

    order_id = generate_order_id()
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=cart.restaurant.id,
        confirmation_id=preview.confirmation_id,
        status="PLACED",
        delivery_address=preview.delivery_address,
        subtotal=totals["subtotal"],
        delivery_fee=totals["delivery_fee"],
        total_amount=totals["total"],
        estimated_eta_minutes=preview.estimated_eta_minutes,
        placed_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()

    for item in cart.items:
        line_total = (Decimal(str(item.dish.price)) * item.quantity).quantize(Decimal("0.01"))
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=item.dish.id,
                dish_name=item.dish.name,
                veg_type=item.dish.veg_type,
                quantity=item.quantity,
                unit_price=item.dish.price,
                line_total=line_total,
            )
        )

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=None,
            to_status="PLACED",
            note=STATUS_NOTES["PLACED"],
            created_at=now,
        )
    )

    # Clear cart inside the same transaction
    for item in list(cart.items):
        db.delete(item)
    cart.restaurant_id = None
    cart.updated_at = now

    db.commit()
    return track_order(db, user, order.id)


def _load_order(db: Session, order_id: str) -> Optional[Order]:
    return db.execute(
        select(Order)
        .options(
            joinedload(Order.restaurant),
            joinedload(Order.items),
            joinedload(Order.status_history),
        )
        .where(Order.id == order_id.strip())
    ).unique().scalar_one_or_none()


def serialize_order(order: Order) -> dict[str, Any]:
    timeline = [
        {
            "from_status": h.from_status,
            "status": h.to_status,
            "note": h.note,
            "timestamp": h.created_at.isoformat(),
        }
        for h in sorted(order.status_history, key=lambda x: x.created_at)
    ]
    latest = timeline[-1] if timeline else None
    return {
        "order_id": order.id,
        "status": order.status,
        "can_cancel": order.status in CANCELLABLE_STATUSES,
        "restaurant": _serialize_restaurant(order.restaurant, include_safe_description=False),
        "delivery_address": order.delivery_address,
        "items": [
            {
                "dish_id": i.dish_id,
                "dish_name": i.dish_name,
                "veg_type": i.veg_type,
                "quantity": i.quantity,
                "unit_price": float(i.unit_price),
                "line_total": float(i.line_total),
            }
            for i in order.items
        ],
        "subtotal": float(order.subtotal),
        "delivery_fee": float(order.delivery_fee),
        "total": float(order.total_amount),
        "estimated_eta_minutes": order.estimated_eta_minutes,
        "placed_at": order.placed_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "delivered_at": order.delivered_at.isoformat() if order.delivered_at else None,
        "cancelled_at": order.cancelled_at.isoformat() if order.cancelled_at else None,
        "latest_update": latest,
        "timeline": timeline,
    }


def track_order(db: Session, user: User, order_id: str) -> dict[str, Any]:
    order = _load_order(db, order_id)
    validated = validate_order_ownership(order, user.id)
    return serialize_order(validated)


def list_user_orders(db: Session, user: User, limit: int = 50) -> list[dict[str, Any]]:
    orders = db.execute(
        select(Order)
        .options(
            joinedload(Order.restaurant),
            joinedload(Order.items),
            joinedload(Order.status_history),
        )
        .where(Order.user_id == user.id)
        .order_by(Order.placed_at.desc())
        .limit(limit)
    ).unique().scalars().all()
    return [serialize_order(o) for o in orders]


def cancel_order(db: Session, user: User, order_id: str) -> dict[str, Any]:
    order = _load_order(db, order_id)
    validated = validate_order_ownership(order, user.id)

    if validated.status == "CANCELLED":
        raise ConflictError("This order is already cancelled.", error_code="ORDER_ALREADY_CANCELLED")
    if validated.status not in CANCELLABLE_STATUSES:
        raise ConflictError(
            f"Order '{validated.id}' cannot be cancelled because it is already '{validated.status}'.",
            error_code="ORDER_NOT_CANCELLABLE",
            details={"current_status": validated.status, "cancellable_statuses": sorted(CANCELLABLE_STATUSES)},
        )

    old_status = validated.status
    now = utcnow()
    validated.status = "CANCELLED"
    validated.cancelled_at = now
    validated.updated_at = now
    db.add(
        OrderStatusHistory(
            order_id=validated.id,
            from_status=old_status,
            to_status="CANCELLED",
            note=STATUS_NOTES["CANCELLED"],
            created_at=now,
        )
    )
    db.commit()
    return track_order(db, user, validated.id)


def advance_order_status(db: Session, order_id: str, *, expected_current: Optional[str] = None) -> Optional[str]:
    """
    Idempotently advance a single order to its next lifecycle state.
    Returns the new status if transitioned, or None if already terminal or raced.
    """
    is_sqlite = db.bind is not None and db.bind.dialect.name == "sqlite"
    stmt = select(Order).where(Order.id == order_id)
    if not is_sqlite:
        stmt = stmt.with_for_update(skip_locked=True)
    order = db.execute(stmt).scalar_one_or_none()
    if order is None:
        return None
    if expected_current and order.status != expected_current:
        return None
    next_status = ALLOWED_NEXT_STATUS.get(order.status)
    if not next_status:
        return None

    old_status = order.status
    now = utcnow()
    order.status = next_status
    order.updated_at = now
    if next_status == "DELIVERED":
        order.delivered_at = now

    db.add(
        OrderStatusHistory(
            order_id=order.id,
            from_status=old_status,
            to_status=next_status,
            note=STATUS_NOTES.get(next_status, f"Status updated to {next_status}."),
            created_at=now,
        )
    )
    db.commit()
    return next_status
