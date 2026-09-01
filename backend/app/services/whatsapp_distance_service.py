"""Haversine distance calculation for delivery radius checking."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in km between two GPS points."""
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return EARTH_RADIUS_KM * 2 * asin(sqrt(a))


def is_within_delivery_radius(
    customer_lat: float,
    customer_lon: float,
    store_lat: float,
    store_lon: float,
    radius_km: float,
) -> bool:
    """Check if a GPS point is within the store's delivery radius."""
    distance = haversine_km(customer_lat, customer_lon, store_lat, store_lon)
    return distance <= radius_km
