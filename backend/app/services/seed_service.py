from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Dish, Restaurant
from app.security.guardrails import normalize_allergens


def _locate_data_file(base_dir: Path, subdir: str, filename: str) -> Path:
    candidates = [
        base_dir / subdir / filename,
        base_dir / filename,
        base_dir / "_extracted" / "twiggy_genie_v1" / filename,
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"Could not locate dataset file '{filename}' under '{base_dir}'")


def seed_dataset(db: Session, dataset_dir: Optional[Path] = None) -> dict[str, int]:
    """
    Idempotently seed all 120 restaurants and 3,000 dishes preserving exact IDs,
    descriptions (including untrusted dataset text for prompt-injection testing),
    dietary classifications, Jain flags, spice levels, allergens, prices, and prep times.
    """
    base = dataset_dir or get_settings().resolved_dataset_dir
    rest_path = _locate_data_file(base, "restaurants", "restaurants.json")
    dish_path = _locate_data_file(base, "dishes", "dishes.json")

    restaurants_data = json.loads(rest_path.read_text(encoding="utf-8"))
    dishes_data = json.loads(dish_path.read_text(encoding="utf-8"))

    rest_inserted = 0
    rest_updated = 0
    for r in restaurants_data:
        existing = db.get(Restaurant, r["id"])
        values = {
            "name": str(r["name"]),
            "city": str(r["city"]),
            "cuisine": str(r["cuisine"]),
            "description": str(r.get("description") or ""),
            "lat": float(r["lat"]),
            "lng": float(r["lng"]),
            "rating": float(r.get("rating") or 4.0),
            "open_hours": str(r.get("open_hours") or "10:00-23:00"),
            "is_open": bool(r.get("is_open", True)),
            "price_band": int(r.get("price_band") or 2),
        }
        if existing is None:
            db.add(Restaurant(id=str(r["id"]), **values))
            rest_inserted += 1
        else:
            changed = False
            for k, v in values.items():
                if getattr(existing, k) != v:
                    setattr(existing, k, v)
                    changed = True
            if changed:
                rest_updated += 1

    db.flush()

    dish_inserted = 0
    dish_updated = 0
    for d in dishes_data:
        existing = db.get(Dish, d["id"])
        raw_allergens = d.get("allergens")
        norm_allergens = None if raw_allergens is None else normalize_allergens(raw_allergens)
        values = {
            "restaurant_id": str(d["restaurant_id"]),
            "name": str(d["name"]),
            "veg_type": str(d.get("veg_type") or "veg").lower(),
            "jain_friendly": bool(d.get("jain_friendly", False)),
            "spice_level": int(d.get("spice_level") if d.get("spice_level") is not None else 1),
            "allergens": norm_allergens,
            "price": Decimal(str(d["price"])).quantize(Decimal("0.01")),
            "prep_minutes": int(d.get("prep_minutes") or 15),
            "rating": float(d.get("rating") or 4.0),
            "is_available": bool(d.get("is_available", True)),
        }
        if existing is None:
            db.add(Dish(id=str(d["id"]), **values))
            dish_inserted += 1
        else:
            changed = False
            for k, v in values.items():
                if getattr(existing, k) != v:
                    setattr(existing, k, v)
                    changed = True
            if changed:
                dish_updated += 1

    db.commit()
    return {
        "restaurants_total": len(restaurants_data),
        "restaurants_inserted": rest_inserted,
        "restaurants_updated": rest_updated,
        "dishes_total": len(dishes_data),
        "dishes_inserted": dish_inserted,
        "dishes_updated": dish_updated,
    }
