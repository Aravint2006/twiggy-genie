from math import asin, ceil, cos, radians, sin, sqrt

SPEED_KMPH = 20  # assumed average city delivery speed


def distance_km(lat1, lng1, lat2, lng2) -> float:
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def eta_minutes(user, restaurant, prep_minutes: int) -> int:
    km = distance_km(restaurant.lat, restaurant.lng, user.lat, user.lng)
    return prep_minutes + ceil(km / SPEED_KMPH * 60)
