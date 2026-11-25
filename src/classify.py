import math

import pandas as pd

from places import haversine_m

ZONE_PRIORITY = {"desirable": 1, "considerable": 2, "excluded": 3}


def point_in_polygon(lat, lon, coordinates):
    inside = False
    count = len(coordinates)
    for index in range(count):
        lat1, lon1 = coordinates[index]
        lat2, lon2 = coordinates[(index + 1) % count]
        intersects = (lat1 > lat) != (lat2 > lat)
        if not intersects:
            continue
        boundary = (lon2 - lon1) * (lat - lat1) / (lat2 - lat1) + lon1
        if lon < boundary:
            inside = not inside
    return inside


def point_in_zone(lat, lon, zone):
    if zone.get("type") == "circle":
        return haversine_m(lat, lon, zone["lat"], zone["lon"]) <= float(zone["radius_m"])
    if zone.get("type") == "polygon":
        return point_in_polygon(lat, lon, zone["coordinates"])
    return False


def classify_one(place, walking, config):
    if not walking:
        return "excluded", "sin_ruta_peatonal"
    override = config.get("overrides", {}).get(place["id"])
    if override in ("desirable", "considerable", "excluded"):
        return override, "override_manual"

    zones = config.get("manual_zones", [])
    for zone_class in ("excluded", "desirable", "considerable"):
        for zone in zones:
            if zone.get("class") == zone_class and point_in_zone(place["lat"], place["lon"], zone):
                return zone_class, "zona_manual"

    thresholds = config["thresholds"]
    measure = thresholds["measure"]
    value = walking["duration_s"] / 60 if measure == "duration" else walking["distance_m"]
    if value <= float(thresholds["desirable_value"]):
        return "desirable", "umbral_automatico"
    if value <= float(thresholds["considerable_value"]):
        return "considerable", "umbral_automatico"
    return "excluded", "fuera_de_umbral"


def _walking_value(walking, measure):
    if not walking:
        return math.inf
    return walking["duration_s"] / 60 if measure == "duration" else walking["distance_m"]


def make_candidate(place, walking, stop_lookup):
    nearest_stop = stop_lookup.get((walking or {}).get("nearest_stop_id"))
    straight_line = None
    if nearest_stop:
        straight_line = round(
            haversine_m(place["lat"], place["lon"], nearest_stop["lat"], nearest_stop["lon"]),
            1,
        )
    walking_data = None
    if walking:
        duration_s = walking["duration_s"]
        walking_data = {
            "nearest_stop_id": walking["nearest_stop_id"],
            "nearest_stop_name": (nearest_stop or {}).get("name"),
            "distance_m": walking["distance_m"],
            "duration_s": duration_s,
            "duration_min": round(duration_s / 60, 1),
        }
    return {
        "id": place["id"],
        "osm_type": place["osm_type"],
        "osm_id": place["osm_id"],
        "name": place["name"],
        "lat": place["lat"],
        "lon": place["lon"],
        "address": place["address"],
        "category": place["category"],
        "website": place["website"],
        "phone": place["phone"],
        "email": place["email"],
        "rating": None,
        "reviews_count": None,
        "walking": walking_data,
        "straight_line_m": straight_line,
    }


def build_candidates(places, walking_by_id, config, stops=None):
    del config
    stop_lookup = {stop["id"]: stop for stop in (stops or [])}
    return [
        make_candidate(place, walking_by_id.get(place["id"]), stop_lookup)
        for place in places
    ]


def build_dataset(places, walking_by_id, config, stops=None):
    stop_lookup = {stop["id"]: stop for stop in (stops or [])}
    records = []
    rejected = []
    for place in places:
        walking = walking_by_id.get(place["id"])
        zone, reason = classify_one(place, walking, config)
        if zone == "excluded":
            rejected.append({"id": place["id"], "name": place["name"], "reason": reason})
            continue
        record = make_candidate(place, walking, stop_lookup)
        record.update(
            {
                "zone": zone,
                "priority": ZONE_PRIORITY[zone],
                "classification_reason": reason,
            }
        )
        records.append(record)

    if not records:
        return [], rejected

    measure = config["thresholds"]["measure"]
    frame = pd.DataFrame(records)
    frame["_metric"] = [
        _walking_value(record["walking"], measure) for record in records
    ]
    frame = frame.sort_values(
        ["priority", "_metric", "name"], ascending=[True, True, True], kind="stable"
    ).drop(columns=["_metric"])
    ordered = frame.to_dict("records")
    for rank, record in enumerate(ordered, start=1):
        record["rank"] = rank
    return ordered, rejected
