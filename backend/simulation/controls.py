import math

# Headings and wind directions are in degrees, 0 = north, clockwise. Wind direction is where the wind comes FROM.
# Speeds are in knots, time steps in seconds. 1 knot = 1 nautical mile/hour and 1 nm = 1 minute of latitude.


def wrap_angle(angle):
    """Wrap an angle to [-180, 180)."""
    return (angle + 180) % 360 - 180


def get_twa(heading, wind_direction):
    """True wind angle: 0 = head to wind, 180 = dead downwind. Always positive (polar is symmetric)."""
    return abs(wrap_angle(wind_direction - heading))


def turn_heading(heading, target_heading, turn_rate, dt):
    """Turn toward target_heading by at most turn_rate (deg/s) over dt seconds, taking the short way round."""
    change = wrap_angle(target_heading - heading)
    max_change = turn_rate * dt
    change = max(-max_change, min(max_change, change))
    return (heading + change) % 360


def bearing_to(lat1, lon1, lat2, lon2):
    """Initial bearing in degrees from point 1 to point 2."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(x, y)) % 360


def distance_nm(lat1, lon1, lat2, lon2):
    """Flat-earth distance in nautical miles (fine at race scale)."""
    dy = (lat2 - lat1) * 60
    dx = (lon2 - lon1) * 60 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(dx, dy)


def segment_distance_nm(lat, lon, lat1, lon1, lat2, lon2):
    """Shortest distance in nautical miles from the point (lat, lon) to the segment (lat1, lon1)-(lat2, lon2)."""
    k = math.cos(math.radians(lat1))                      # flat-earth projection around the segment start
    px, py = (lon - lon1) * 60 * k, (lat - lat1) * 60
    sx, sy = (lon2 - lon1) * 60 * k, (lat2 - lat1) * 60
    length2 = sx * sx + sy * sy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, (px * sx + py * sy) / length2))
    return math.hypot(px - t * sx, py - t * sy)


def update_position(lat, lon, heading, speed, dt):
    """Move the boat along its heading. Returns the new (lat, lon)."""
    distance_nm = speed * dt / 3600
    dlat = distance_nm * math.cos(math.radians(heading)) / 60
    dlon = distance_nm * math.sin(math.radians(heading)) / (60 * math.cos(math.radians(lat)))
    return lat + dlat, lon + dlon
