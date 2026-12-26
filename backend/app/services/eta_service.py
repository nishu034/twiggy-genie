from __future__ import annotations

import math
from typing import Optional

from app.models.entities import Dish, Restaurant, UserProfile

# City-center reference coordinates used when a user profile lacks explicit GPS coordinates.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

# Documented ETA & delivery fee model parameters:
# - Road distance factor: 1.3x great-circle (Haversine) distance
# - Average urban courier speed: 22 km/h (~2.73 min/km)
# - Handover/dispatch buffer: 4 minutes
# - Travel time clamped to [5, 45] minutes for realistic urban delivery
# - Total ETA = max(dish.prep_minutes) + travel_minutes
ROAD_DISTANCE_FACTOR = 1.3
AVG_COURIER_SPEED_KMH = 22.0
HANDOVER_BUFFER_MINUTES = 4
MIN_TRAVEL_MINUTES = 5
MAX_TRAVEL_MINUTES = 45

BASE_DELIVERY_FEE = 20.0
PER_KM_DELIVERY_FEE = 4.0
MIN_DELIVERY_FEE = 20.0
MAX_DELIVERY_FEE = 60.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometers between two lat/lng points."""
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


def get_user_coordinates(profile: Optional[UserProfile], city: Optional[str] = None) -> tuple[float, float]:
    if profile is not None and profile.lat is not None and profile.lng is not None:
        return (profile.lat, profile.lng)
    target_city = (city or (profile.city if profile else "") or "bengaluru").strip().lower()
    return CITY_CENTERS.get(target_city, CITY_CENTERS["bengaluru"])


def calculate_distance_km(
    restaurant: Restaurant,
    profile: Optional[UserProfile] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
) -> float:
    if user_lat is not None and user_lng is not None:
        origin = (user_lat, user_lng)
    else:
        origin = get_user_coordinates(profile, city=restaurant.city)
    crow_km = haversine_km(origin[0], origin[1], restaurant.lat, restaurant.lng)
    road_km = crow_km * ROAD_DISTANCE_FACTOR
    # Cap inter-city test lookups softly at 25km so ETA stays readable while still varying by distance
    return round(min(road_km, 25.0), 2)


def calculate_travel_minutes(distance_km: float) -> int:
    raw_minutes = (distance_km / AVG_COURIER_SPEED_KMH) * 60.0 + HANDOVER_BUFFER_MINUTES
    return max(MIN_TRAVEL_MINUTES, min(MAX_TRAVEL_MINUTES, int(round(raw_minutes))))


def calculate_eta_minutes(
    restaurant: Restaurant,
    prep_minutes: int,
    profile: Optional[UserProfile] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
) -> dict[str, int | float]:
    """
    ETA = dish prep_minutes + estimated travel time (distance-based).
    Returns distance_km, prep_minutes, travel_minutes, and total eta_minutes.
    """
    distance_km = calculate_distance_km(restaurant, profile, user_lat=user_lat, user_lng=user_lng)
    travel_minutes = calculate_travel_minutes(distance_km)
    eta = int(prep_minutes) + travel_minutes
    return {
        "distance_km": distance_km,
        "prep_minutes": int(prep_minutes),
        "travel_minutes": travel_minutes,
        "eta_minutes": eta,
    }


def calculate_delivery_fee(distance_km: float) -> float:
    fee = BASE_DELIVERY_FEE + distance_km * PER_KM_DELIVERY_FEE
    return float(max(MIN_DELIVERY_FEE, min(MAX_DELIVERY_FEE, round(fee))))


def min_prep_for_dishes(dishes: list[Dish]) -> int:
    if not dishes:
        return 15
    return min(d.prep_minutes for d in dishes)


def max_prep_for_dishes(dishes: list[Dish]) -> int:
    if not dishes:
        return 15
    return max(d.prep_minutes for d in dishes)
