import csv
import json
from datetime import datetime, timezone

from config import resolve_path
from visualize import generate_interface, generate_map

CSV_FIELDS = [
    "rank",
    "id",
    "osm_type",
    "osm_id",
    "name",
    "lat",
    "lon",
    "address_street",
    "address_housenumber",
    "address_city",
    "address_postcode",
    "address_formatted",
    "category_primary",
    "category_tags",
    "website",
    "phone",
    "email",
    "rating",
    "reviews_count",
    "nearest_stop_id",
    "nearest_stop_name",
    "distance_m",
    "duration_s",
    "duration_min",
    "straight_line_m",
    "zone",
    "classification_reason",
]

LIMITATIONS = [
    "OpenStreetMap no proporciona valoraciones ni cantidad de reseñas; ambos campos se exportan como null.",
    "El correo electrónico depende de las etiquetas email/contact:email y suele estar ausente.",
    "La distancia y el tiempo a pie provienen del grafo peatonal de OSRM (FOSSGIS), sin tráfico en tiempo real.",
    "Los servidores públicos Overpass y OSRM tienen límites de uso; las respuestas se cachean localmente.",
    "Las zonas dibujadas manualmente se usan como reglas de clasificación, no como isocronas exactas.",
    "La cobertura de líneas y comercios depende de lo mapeado en OpenStreetMap para San Salvador de Jujuy.",
]


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def write_json(path, payload):
    target = resolve_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(_jsonable(payload), handle, ensure_ascii=False, indent=2)
    return target


def csv_row(record):
    address = record.get("address") or {}
    category = record.get("category") or {}
    walking = record.get("walking") or {}
    return {
        "rank": record.get("rank"),
        "id": record.get("id"),
        "osm_type": record.get("osm_type"),
        "osm_id": record.get("osm_id"),
        "name": record.get("name"),
        "lat": record.get("lat"),
        "lon": record.get("lon"),
        "address_street": address.get("street"),
        "address_housenumber": address.get("housenumber"),
        "address_city": address.get("city"),
        "address_postcode": address.get("postcode"),
        "address_formatted": address.get("formatted"),
        "category_primary": category.get("primary"),
        "category_tags": "|".join(category.get("tags") or []),
        "website": record.get("website"),
        "phone": record.get("phone"),
        "email": record.get("email"),
        "rating": record.get("rating"),
        "reviews_count": record.get("reviews_count"),
        "nearest_stop_id": walking.get("nearest_stop_id"),
        "nearest_stop_name": walking.get("nearest_stop_name"),
        "distance_m": walking.get("distance_m"),
        "duration_s": walking.get("duration_s"),
        "duration_min": walking.get("duration_min"),
        "straight_line_m": record.get("straight_line_m"),
        "zone": record.get("zone"),
        "classification_reason": record.get("classification_reason"),
    }


def write_csv(path, records):
    target = resolve_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow(_jsonable(csv_row(record)))
    return target


def export_dataset(
    records,
    rejected,
    stops,
    config,
    relations=None,
    route_geometry=None,
    search_bbox=None,
    candidates=None,
):
    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "area": config["area"],
        "search_bbox": search_bbox or config["area"]["bbox"],
        "bus_line_ref": config["bus_line_ref"],
        "match_variants": config.get("match_variants", True),
        "route_relations": [
            {
                "id": relation["id"],
                "ref": relation["ref"],
                "name": relation["name"],
                "operator": relation.get("operator"),
            }
            for relation in (relations or [])
        ],
        "route_geometry_segments": len(route_geometry or []),
        "stop_count": sum(1 for item in stops if item.get("kind") != "reference"),
        "reference_point_count": sum(1 for item in stops if item.get("kind") == "reference"),
        "thresholds": config["thresholds"],
        "counts": {
            "candidates": len(candidates or records),
            "kept": len(records),
            "rejected": len(rejected),
        },
        "sources": {
            "places": "OpenStreetMap vía Overpass API (ODbL)",
            "stops": "OpenStreetMap vía Overpass API (ODbL)",
            "walking": "FOSSGIS OSRM routed-foot",
        },
        "limitations": LIMITATIONS,
    }
    dataset = {
        "metadata": metadata,
        "stops": stops,
        "establishments": records,
        "candidates": candidates or records,
    }
    paths = {
        "establishments": write_json(config["output"]["establishments"], dataset),
        "csv": write_csv(
            config["output"].get("establishments_csv", "data/processed/establishments.csv"),
            records,
        ),
        "rejected": write_json(
            config["output"]["rejected"],
            {"metadata": {"count": len(rejected)}, "items": rejected},
        ),
        "metadata": write_json(config["output"]["metadata"], metadata),
    }
    candidate_path = config["output"].get("candidates")
    if candidate_path:
        paths["candidates"] = write_json(
            candidate_path,
            {"metadata": metadata, "candidates": dataset["candidates"]},
        )
    map_path = generate_map(
        dataset,
        config,
        route_geometry or [],
        resolve_path(config["output"]["map"]),
    )
    paths["map"] = map_path
    paths["interface"] = generate_interface(
        dataset,
        config,
        route_geometry or [],
        resolve_path(config["output"].get("interface", "output/interfaz.html")),
    )
    return paths
