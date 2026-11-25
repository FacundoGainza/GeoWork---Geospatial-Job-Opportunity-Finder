import math


def _quote(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def build_places_query(config, bbox):
    south, west, north, east = bbox
    statements = []
    for key, values in config["categories"].items():
        for value in values:
            statements.append(
                f'nwr["name"]["{_quote(key)}"="{_quote(value)}"]({south},{west},{north},{east});'
            )
    if not statements:
        raise ValueError("No hay categorías configuradas para consultar")
    return "(" + "".join(statements) + ");out center tags;"


def haversine_m(lat1, lon1, lat2, lon2):
    radius = 6371000
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def normalize_place(element):
    tags = element.get("tags", {}) or {}
    center = element.get("center") or {}
    lat = element.get("lat") or center.get("lat")
    lon = element.get("lon") or center.get("lon")
    if lat is None or lon is None:
        return None
    name = tags.get("name") or tags.get("name:es") or tags.get("brand")
    if not name:
        return None
    address_parts = []
    street = tags.get("addr:street")
    housenumber = tags.get("addr:housenumber")
    if street and housenumber:
        address_parts.append(f"{street} {housenumber}")
    elif street:
        address_parts.append(street)
    elif housenumber:
        address_parts.append(housenumber)
    for key in ("addr:city", "addr:town", "addr:postcode"):
        if tags.get(key):
            address_parts.append(tags[key])
    formatted_address = tags.get("addr:full") or ", ".join(address_parts) or None
    category_primary = None
    for key in ("shop", "amenity", "office", "craft", "healthcare", "tourism"):
        if tags.get(key):
            category_primary = tags[key]
            break
    category_tags = [
        f"{key}={tags[key]}"
        for key in ("shop", "amenity", "office", "craft", "healthcare", "tourism")
        if tags.get(key)
    ]
    return {
        "id": f"{element['type']}/{element['id']}",
        "osm_type": element["type"],
        "osm_id": element["id"],
        "name": name,
        "lat": lat,
        "lon": lon,
        "address": {
            "street": street,
            "housenumber": housenumber,
            "city": tags.get("addr:city") or tags.get("addr:town"),
            "postcode": tags.get("addr:postcode"),
            "formatted": formatted_address,
        },
        "category": {"primary": category_primary, "tags": category_tags},
        "website": tags.get("website") or tags.get("contact:website") or tags.get("url"),
        "phone": tags.get("phone") or tags.get("contact:phone") or tags.get("telephone"),
        "email": tags.get("email") or tags.get("contact:email"),
        "raw_tags": tags,
    }


def matches_excluded(tags, excluded_tags):
    for key, values in excluded_tags.items():
        if key not in tags:
            continue
        if "*" in values or tags[key] in values:
            return f"{key}={tags[key]}"
    return None


def has_configured_category(tags, categories):
    for key, values in categories.items():
        if tags.get(key) in values:
            return True
    return False


def fetch_places(client, config, bbox):
    statements = build_places_query(config, bbox)
    payload = client.query(statements, cache_label="establishments")
    places = {}
    for element in payload["elements"]:
        key = f"{element['type']}/{element['id']}"
        if key not in places:
            places[key] = element
    return list(places.values())


def normalize_and_filter(elements, config):
    places = []
    rejected = []
    excluded_tags = config.get("excluded_tags", {})
    categories = config.get("categories", {})
    for element in elements:
        place = normalize_place(element)
        identifier = f"{element.get('type')}/{element.get('id')}"
        if place is None:
            rejected.append(
                {
                    "id": identifier,
                    "name": (element.get("tags") or {}).get("name"),
                    "reason": "sin_nombre_o_coordenadas",
                }
            )
            continue
        exclusion = matches_excluded(place["raw_tags"], excluded_tags)
        if exclusion:
            rejected.append(
                {"id": place["id"], "name": place["name"], "reason": f"excluido_por_tag:{exclusion}"}
            )
            continue
        if not has_configured_category(place["raw_tags"], categories):
            rejected.append(
                {"id": place["id"], "name": place["name"], "reason": "categoria_no_configurada"}
            )
            continue
        places.append(place)
    return places, rejected


def load_places_from_payload(payload, config):
    elements = payload.get("elements", [])
    return normalize_and_filter(elements, config)
