import math
import re

from overpass_client import OverpassError


def ref_matches(candidate, requested, match_variants=True):
    candidate = str(candidate or "").strip().upper()
    requested = str(requested or "").strip().upper()
    if not candidate or not requested:
        return False
    if candidate == requested:
        return True
    if not match_variants:
        return False
    match = re.match(r"^(\d+)", requested)
    base = match.group(1) if match else requested
    return bool(re.fullmatch(re.escape(base) + r"[A-Z]+", candidate))


def fetch_route_relations(client, config):
    south, west, north, east = config["area"]["bbox"]
    statements = (
        f'rel["type"="route"]["route"="bus"]["ref"]({south},{west},{north},{east});'
        "out tags;"
    )
    payload = client.query(statements, cache_label="bus_routes")
    relations = []
    for element in payload["elements"]:
        tags = element.get("tags", {})
        relations.append(
            {
                "id": element["id"],
                "osm_type": element["type"],
                "ref": tags.get("ref", ""),
                "name": tags.get("name") or f"Línea {tags.get('ref', element['id'])}",
                "operator": tags.get("operator"),
                "from": tags.get("from"),
                "to": tags.get("to"),
                "tags": tags,
            }
        )
    requested = config["bus_line_ref"]
    match_variants = config.get("match_variants", True)
    matched = [
        relation
        for relation in relations
        if ref_matches(relation["ref"], requested, match_variants)
    ]
    if not matched:
        available = sorted({relation["ref"] for relation in relations if relation["ref"]})
        raise OverpassError(
            f"No se encontró la línea '{requested}'. Refs disponibles: {', '.join(available) or 'ninguna'}"
        )
    return matched


def fetch_stops(client, config, relations):
    ids = "".join(f"rel({relation['id']});" for relation in relations)
    if not ids:
        return []
    statements = (
        f"({ids})->.routes;"
        '(node(r.routes:"platform");node(r.routes:"stop"););'
        "out center tags;"
    )
    payload = client.query(statements, cache_label="bus_stops")
    stops = {}
    for element in payload["elements"]:
        if element.get("type") != "node":
            continue
        tags = element.get("tags", {})
        lat = element.get("lat") or element.get("center", {}).get("lat")
        lon = element.get("lon") or element.get("center", {}).get("lon")
        if lat is None or lon is None:
            continue
        key = f"node/{element['id']}"
        name = tags.get("name") or tags.get("ref") or f"Parada {element['id']}"
        stops[key] = {
            "id": key,
            "osm_type": "node",
            "osm_id": element["id"],
            "name": name,
            "lat": lat,
            "lon": lon,
            "kind": "stop",
            "tags": tags,
        }
    return list(stops.values())


def build_reference_stops(config):
    origins = []
    for index, point in enumerate(config.get("reference_points", []), start=1):
        origins.append(
            {
                "id": f"reference/{index}",
                "osm_type": "reference",
                "osm_id": index,
                "name": point.get("name") or f"Punto elegido {index}",
                "lat": point["lat"],
                "lon": point["lon"],
                "kind": "reference",
                "tags": point.get("tags", {}),
            }
        )
    return origins


def fetch_route_geometry(client, relations):
    ids = "".join(f"rel({relation['id']});" for relation in relations)
    if not ids:
        return []
    statements = f"({ids});out geom;"
    payload = client.query(statements, cache_label="bus_route_geometry")
    lines = []
    for element in payload["elements"]:
        for member in element.get("members", []):
            geometry = member.get("geometry") or []
            if member.get("type") == "way" and len(geometry) >= 2:
                lines.append(
                    [[point["lat"], point["lon"]] for point in geometry]
                )
    return lines


def compute_search_bbox(stops, config, padding_m=300):
    south, west, north, east = config["area"]["bbox"]
    if not stops:
        return [south, west, north, east]
    thresholds = config["thresholds"]
    if thresholds["measure"] == "duration":
        estimated_m = float(thresholds["considerable_value"]) * 80
    else:
        estimated_m = float(thresholds["considerable_value"])
    padding = max(padding_m, estimated_m + 150)
    latitudes = [stop["lat"] for stop in stops]
    longitudes = [stop["lon"] for stop in stops]
    mean_lat = sum(latitudes) / len(latitudes)
    lat_delta = padding / 111320
    lon_delta = padding / (111320 * max(0.2, math.cos(math.radians(mean_lat))))
    candidate = [
        max(south, min(latitudes) - lat_delta),
        max(west, min(longitudes) - lon_delta),
        min(north, max(latitudes) + lat_delta),
        min(east, max(longitudes) + lon_delta),
    ]
    if candidate[0] >= candidate[2] or candidate[1] >= candidate[3]:
        return [south, west, north, east]
    return candidate
