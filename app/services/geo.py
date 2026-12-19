from __future__ import annotations

import math


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """計算兩組經緯度之間的距離（公尺）。"""
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius_m * c


def bounding_box(lat: float, lng: float, radius_m: float) -> tuple[float, float, float, float]:
    """依中心點與半徑（公尺）回傳 (min_lat, max_lat, min_lng, max_lng)。"""
    lat_delta = radius_m / 111_320.0
    cos_lat = max(math.cos(math.radians(lat)), 0.01)
    lng_delta = radius_m / (111_320.0 * cos_lat)
    return (lat - lat_delta, lat + lat_delta, lng - lng_delta, lng + lng_delta)
