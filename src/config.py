import json
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = ROOT / "config" / "default_config.json"


def deep_merge(base, override):
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result


def load_default_config():
    with DEFAULT_CONFIG_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_config(path=None):
    config = load_default_config()
    if path is not None:
        config_path = Path(path)
        if not config_path.is_absolute():
            config_path = ROOT / config_path
        with config_path.open("r", encoding="utf-8") as handle:
            user_config = json.load(handle)
        config = deep_merge(config, user_config)
    legacy_point = config.pop("reference_point", None)
    if legacy_point and not config.get("reference_points"):
        config["reference_points"] = [legacy_point]
    validate_config(config)
    return config


def validate_config(config):
    bbox = config.get("area", {}).get("bbox")
    if not isinstance(bbox, list) or len(bbox) != 4:
        raise ValueError("area.bbox debe tener 4 valores: [sur, oeste, norte, este]")
    south, west, north, east = bbox
    if not (-90 <= south <= 90 and -90 <= north <= 90):
        raise ValueError("area.bbox latitud fuera de rango")
    if not (-180 <= west <= 180 and -180 <= east <= 180):
        raise ValueError("area.bbox longitud fuera de rango")
    if south >= north or west >= east:
        raise ValueError("area.bbox debe cumplir sur < norte y oeste < este")

    thresholds = config.get("thresholds", {})
    measure = thresholds.get("measure")
    if measure not in ("duration", "distance"):
        raise ValueError("thresholds.measure debe ser 'duration' o 'distance'")
    desirable = thresholds.get("desirable_value")
    considerable = thresholds.get("considerable_value")
    if not isinstance(desirable, (int, float)) or not isinstance(considerable, (int, float)):
        raise ValueError("Los umbrales deben ser numéricos")
    if desirable < 0 or considerable <= desirable:
        raise ValueError("Se requiere 0 <= desirable_value < considerable_value")
    if measure == "duration" and considerable > 120:
        raise ValueError("El umbral de duración no puede superar 120 minutos")
    if measure == "distance" and considerable > 5000:
        raise ValueError("El umbral de distancia no puede superar 5000 metros")

    ref = config.get("bus_line_ref")
    if ref is None or not str(ref).strip():
        raise ValueError("bus_line_ref es obligatorio")

    categories = config.get("categories", {})
    if not isinstance(categories, dict) or not categories:
        raise ValueError("categories debe contener al menos una lista de valores")
    for key, values in categories.items():
        if not isinstance(key, str) or not isinstance(values, list) or not values:
            raise ValueError(f"categories.{key} debe ser una lista no vacía")

    routing = config.get("routing", {})
    if routing.get("rate_limit_rps", 0) <= 0:
        raise ValueError("routing.rate_limit_rps debe ser mayor a 0")
    for key in ("batch_sources", "batch_destinations"):
        if routing.get(key, 0) < 1:
            raise ValueError(f"routing.{key} debe ser al menos 1")

    for zone in config.get("manual_zones", []):
        if zone.get("class") not in ("desirable", "considerable", "excluded"):
            raise ValueError("manual_zones[].class no es válida")
        if zone.get("type") == "circle":
            if zone.get("radius_m", 0) <= 0:
                raise ValueError("manual_zones circle requiere radius_m > 0")
            _validate_latlon(zone.get("lat"), zone.get("lon"), "manual_zones circle")
        elif zone.get("type") == "polygon":
            coords = zone.get("coordinates")
            if not isinstance(coords, list) or len(coords) < 3:
                raise ValueError("manual_zones polygon requiere al menos 3 puntos")
            for lat, lon in coords:
                _validate_latlon(lat, lon, "manual_zones polygon")
        else:
            raise ValueError("manual_zones[].type debe ser 'circle' o 'polygon'")

    for osm_id, value in config.get("overrides", {}).items():
        if value not in ("desirable", "considerable", "excluded"):
            raise ValueError(f"override inválido para {osm_id}")

    reference_points = config.get("reference_points", [])
    if not isinstance(reference_points, list):
        raise ValueError("reference_points debe ser una lista")
    for index, point in enumerate(reference_points):
        if not isinstance(point, dict):
            raise ValueError(f"reference_points[{index}] debe ser un objeto")
        _validate_latlon(point.get("lat"), point.get("lon"), f"reference_points[{index}]")


def _validate_latlon(lat, lon, label):
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        raise ValueError(f"{label} requiere lat y lon numéricos")
    if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
        raise ValueError(f"{label} fuera de rango")


def resolve_path(value):
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    return path
