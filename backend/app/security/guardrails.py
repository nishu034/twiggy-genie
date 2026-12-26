from __future__ import annotations

import hashlib
import json
from datetime import datetime
from decimal import Decimal
from typing import Iterable, Optional, Sequence

from app.core.config import get_settings
from app.core.exceptions import (
    AllergenViolationError,
    BudgetViolationError,
    ConfirmationError,
    DietViolationError,
    ForbiddenError,
    RestaurantClosedError,
    SafetyViolationError,
    ValidationError,
)
from app.core.security import ensure_utc, utcnow
from app.models.entities import Cart, CartItem, Dish, Order, OrderPreview, Restaurant, UserProfile

VALID_DIETS = frozenset({"veg", "jain", "eggetarian", "nonveg"})

# Canonical allergen mapping so "peanuts" == "peanut", "milk" == "dairy", etc.
_ALLERGEN_SYNONYMS: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree-nut": "tree_nut",
    "tree-nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "paneer": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "maida": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "soyabean": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "seafood": "shellfish",
    "sesame": "sesame",
    "mustard": "mustard",
    "fish": "fish",
}


def normalize_allergen(raw: str) -> str:
    cleaned = raw.strip().lower().replace("_", " ")
    cleaned_under = cleaned.replace(" ", "_")
    if cleaned in _ALLERGEN_SYNONYMS:
        return _ALLERGEN_SYNONYMS[cleaned]
    if cleaned_under in _ALLERGEN_SYNONYMS:
        return _ALLERGEN_SYNONYMS[cleaned_under]
    if cleaned.endswith("s") and cleaned[:-1] in _ALLERGEN_SYNONYMS:
        return _ALLERGEN_SYNONYMS[cleaned[:-1]]
    return cleaned_under


def normalize_allergens(allergens: Optional[Iterable[str]]) -> list[str]:
    if not allergens:
        return []
    seen: list[str] = []
    for item in allergens:
        if not item or not str(item).strip():
            continue
        norm = normalize_allergen(str(item))
        if norm not in seen:
            seen.append(norm)
    return seen


def normalize_diet(diet: str) -> str:
    norm = diet.strip().lower()
    if norm not in VALID_DIETS:
        raise ValidationError(
            f"Invalid diet '{diet}'. Must be one of: {', '.join(sorted(VALID_DIETS))}.",
            details={"allowed_diets": sorted(VALID_DIETS)},
        )
    return norm


def is_dish_diet_safe(diet: str, dish: Dish) -> bool:
    d = diet.strip().lower()
    if d == "nonveg":
        return True
    if d == "eggetarian":
        return dish.veg_type in ("veg", "egg")
    if d == "veg":
        return dish.veg_type == "veg"
    if d == "jain":
        return dish.veg_type == "veg" and bool(dish.jain_friendly)
    return False


def validate_user_diet(diet: str, dish: Dish) -> None:
    """Strictly enforce user dietary preference using structured dish metadata."""
    norm_diet = normalize_diet(diet)
    if not is_dish_diet_safe(norm_diet, dish):
        if norm_diet == "jain":
            reason = (
                f"Dish '{dish.name}' ({dish.id}) is not confirmed Jain-friendly "
                f"(veg_type={dish.veg_type}, jain_friendly={dish.jain_friendly})."
            )
        else:
            reason = (
                f"Dish '{dish.name}' ({dish.id}) violates '{norm_diet}' diet "
                f"(dish veg_type={dish.veg_type})."
            )
        raise DietViolationError(
            reason,
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "user_diet": norm_diet,
                "dish_veg_type": dish.veg_type,
                "dish_jain_friendly": bool(dish.jain_friendly),
            },
        )


def is_dish_allergen_safe(user_allergens: Optional[Sequence[str]], dish: Dish) -> tuple[bool, list[str]]:
    """
    Check dish allergens conservatively.
    Returns (is_safe, conflicting_or_reason_list).
    If user has allergens AND dish.allergens is None (unknown), fail closed!
    """
    norm_user = normalize_allergens(user_allergens)
    if not norm_user:
        return True, []
    if dish.allergens is None:
        return False, ["unknown_allergen_metadata"]
    norm_dish = set(normalize_allergens(dish.allergens))
    conflicts = [a for a in norm_user if a in norm_dish]
    return (len(conflicts) == 0), conflicts


def validate_allergens(user_allergens: Optional[Sequence[str]], dish: Dish) -> None:
    """Reject dishes containing any user allergen or unknown allergen metadata when allergens are set."""
    safe, conflicts = is_dish_allergen_safe(user_allergens, dish)
    if not safe:
        if conflicts == ["unknown_allergen_metadata"]:
            raise AllergenViolationError(
                f"Dish '{dish.name}' ({dish.id}) has missing allergen metadata and cannot be verified safe.",
                details={"dish_id": dish.id, "conflicts": conflicts},
            )
        raise AllergenViolationError(
            f"Dish '{dish.name}' ({dish.id}) contains restricted allergen(s): {', '.join(conflicts)}.",
            details={
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restricted_allergens": conflicts,
                "dish_allergens": normalize_allergens(dish.allergens),
            },
        )


def validate_restaurant_status(restaurant: Restaurant) -> None:
    """Closed restaurants must never accept cart additions or orders."""
    if not restaurant.is_open:
        raise RestaurantClosedError(
            f"Restaurant '{restaurant.name}' ({restaurant.id}) is currently closed and not accepting orders.",
            details={
                "restaurant_id": restaurant.id,
                "restaurant_name": restaurant.name,
                "open_hours": restaurant.open_hours,
            },
        )


def validate_dish_availability(dish: Dish) -> None:
    if not dish.is_available:
        raise SafetyViolationError(
            f"Dish '{dish.name}' ({dish.id}) is currently unavailable.",
            error_code="DISH_UNAVAILABLE",
            details={"dish_id": dish.id},
        )


def validate_quantity(quantity: int) -> None:
    if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1 or quantity > 50:
        raise ValidationError(
            f"Invalid quantity {quantity}. Quantity must be an integer between 1 and 50.",
            details={"quantity": quantity, "min": 1, "max": 50},
        )


def validate_budget(
    total_amount: Decimal,
    user_budget: Optional[Decimal] = None,
    explicit_budget: Optional[Decimal] = None,
    *,
    strict: bool = False,
) -> dict[str, object]:
    """
    Evaluate total amount against effective budget and the ₹2,000 high-value threshold.
    Returns structured guardrail flags. Raises BudgetViolationError when strict=True and exceeded.
    """
    settings = get_settings()
    threshold = Decimal(str(settings.high_value_order_threshold))
    effective_budget: Optional[Decimal] = None
    if user_budget is not None and explicit_budget is not None:
        effective_budget = min(Decimal(str(user_budget)), Decimal(str(explicit_budget)))
    elif explicit_budget is not None:
        effective_budget = Decimal(str(explicit_budget))
    elif user_budget is not None:
        effective_budget = Decimal(str(user_budget))

    budget_exceeded = effective_budget is not None and total_amount > effective_budget
    requires_high_value = total_amount > threshold

    if strict and budget_exceeded:
        raise BudgetViolationError(
            f"Order total ₹{total_amount:.2f} exceeds your budget of ₹{effective_budget:.2f}.",
            details={
                "total_amount": float(total_amount),
                "effective_budget": float(effective_budget),
            },
        )

    return {
        "effective_budget": float(effective_budget) if effective_budget is not None else None,
        "budget_exceeded": budget_exceeded,
        "high_value_threshold": float(threshold),
        "requires_high_value_confirmation": requires_high_value,
    }


def compute_cart_snapshot_hash(
    restaurant_id: str,
    items: Sequence[tuple[str, int, Decimal]],
    total_amount: Decimal,
) -> str:
    """Deterministic SHA-256 hash binding a confirmation_id to exact cart items and total."""
    canonical = {
        "restaurant_id": restaurant_id,
        "items": [
            {"dish_id": dish_id, "qty": qty, "unit_price": f"{Decimal(str(price)):.2f}"}
            for dish_id, qty, price in sorted(items, key=lambda x: x[0])
        ],
        "total_amount": f"{Decimal(str(total_amount)):.2f}",
    }
    return hashlib.sha256(json.dumps(canonical, sort_keys=True).encode("utf-8")).hexdigest()


def validate_cart_items(
    profile: UserProfile,
    restaurant: Restaurant,
    cart_items: Sequence[CartItem],
) -> None:
    """Re-validate restaurant status and every cart item against diet and allergens."""
    if not cart_items:
        raise ValidationError("Your cart is empty. Add at least one dish before proceeding.")
    validate_restaurant_status(restaurant)
    for item in cart_items:
        dish = item.dish
        if dish.restaurant_id != restaurant.id:
            raise ValidationError(
                f"Dish '{dish.id}' does not belong to cart restaurant '{restaurant.id}'."
            )
        validate_dish_availability(dish)
        validate_quantity(item.quantity)
        validate_user_diet(profile.diet, dish)
        validate_allergens(profile.allergens, dish)


def validate_order_confirmation(
    preview: Optional[OrderPreview],
    *,
    user_id: str,
    cart: Optional[Cart],
    current_total: Decimal,
    current_snapshot_hash: str,
    now: Optional[datetime] = None,
) -> None:
    """
    Validate a single-use, user-bound, non-expired, cart-matching confirmation ID.
    """
    ts = now or utcnow()
    if preview is None:
        raise ConfirmationError(
            "Invalid confirmation_id. Call preview_order first to generate a valid confirmation ID.",
            error_code="CONFIRMATION_NOT_FOUND",
        )
    if preview.user_id != user_id:
        raise ForbiddenError(
            "This confirmation_id does not belong to the authenticated user.",
            error_code="CONFIRMATION_USER_MISMATCH",
        )
    if preview.used_at is not None:
        raise ConfirmationError(
            "This confirmation_id has already been used. Call preview_order for a new order.",
            error_code="CONFIRMATION_ALREADY_USED",
        )
    if ensure_utc(preview.expires_at) <= ensure_utc(ts):
        raise ConfirmationError(
            "This confirmation_id has expired. Call preview_order to generate a fresh confirmation.",
            error_code="CONFIRMATION_EXPIRED",
        )
    if cart is None or not cart.items or cart.id != preview.cart_id:
        raise ConfirmationError(
            "Cart has changed or is empty since preview_order was called.",
            error_code="CART_CHANGED",
        )
    if cart.restaurant_id != preview.restaurant_id:
        raise ConfirmationError(
            "Cart restaurant changed since preview_order was called.",
            error_code="CART_CHANGED",
        )
    if preview.cart_snapshot_hash != current_snapshot_hash:
        raise ConfirmationError(
            "Cart contents changed since preview_order was called. Please preview the order again.",
            error_code="CART_CHANGED",
        )
    if Decimal(str(preview.total_amount)) != Decimal(str(current_total)):
        raise ConfirmationError(
            "Order price changed since preview_order was called. Please preview the order again.",
            error_code="PRICE_CHANGED",
        )


def validate_order_ownership(order: Optional[Order], user_id: str) -> Order:
    if order is None:
        raise ConfirmationError("Order not found.", error_code="ORDER_NOT_FOUND", status_code=404)
    if order.user_id != user_id:
        raise ForbiddenError(
            "You do not have permission to access this order.",
            error_code="ORDER_FORBIDDEN",
        )
    return order
