import argparse
import sys
import traceback
from pathlib import Path

SRC_PATH = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC_PATH))

from classify import build_candidates, build_dataset
from config import ROOT, load_config, resolve_path
from export import export_dataset, write_json
from overpass_client import OverpassClient
from places import fetch_places, normalize_and_filter
from routes import (
    build_reference_stops,
    compute_search_bbox,
    fetch_route_geometry,
    fetch_route_relations,
    fetch_stops,
)
from visualize import generate_config_editor
from walking import WalkingClient


def parse_args():
    parser = argparse.ArgumentParser(
        description="Filtra establecimientos cercanos a paradas de una línea de colectivo en OSM"
    )
    parser.add_argument("--config", help="Ruta a un JSON de configuración opcional")
    parser.add_argument("--no-cache", action="store_true", help="Ignorar cachés locales")
    parser.add_argument(
        "--verbose", action="store_true", help="Mostrar el traceback completo si hay errores"
    )
    parser.add_argument(
        "--bbox-padding",
        type=float,
        default=300,
        help="Padding mínimo en metros alrededor de las paradas",
    )
    return parser.parse_args()


def run(args):
    config = load_config(args.config)
    cache_enabled = not args.no_cache

    overpass = OverpassClient(config["overpass"], cache_enabled=cache_enabled)
    relations = fetch_route_relations(overpass, config)
    stops = fetch_stops(overpass, config, relations)
    reference_stops = build_reference_stops(config)
    origins = stops + reference_stops
    if not origins:
        raise RuntimeError(
            "La línea seleccionada no tiene paradas con coordenadas ni hay puntos de referencia configurados"
        )
    search_bbox = compute_search_bbox(origins, config, args.bbox_padding)

    raw_elements = fetch_places(overpass, config, search_bbox)
    raw_output = config["output"].get("raw_places", "data/raw/establishments_raw.json")
    write_json(raw_output, {"bbox": search_bbox, "elements": raw_elements})
    places, rejected_sources = normalize_and_filter(raw_elements, config)

    walking = WalkingClient(config["routing"], cache_enabled=cache_enabled)
    walking_by_id = walking.compute(origins, places, config["thresholds"]["measure"])
    candidates = build_candidates(places, walking_by_id, config, origins)
    records, rejected_classification = build_dataset(places, walking_by_id, config, origins)

    route_geometry = []
    if config.get("include_route_geometry"):
        route_geometry = fetch_route_geometry(overpass, relations)

    paths = export_dataset(
        records,
        rejected_sources + rejected_classification,
        origins,
        config,
        relations,
        route_geometry,
        search_bbox,
        candidates,
    )
    editor_path = resolve_path(
        config["output"].get("editor", "output/editor.html")
    )
    paths["editor"] = generate_config_editor(config, editor_path)

    print(f"Proyecto: {ROOT}")
    print(
        f"Línea: {config['bus_line_ref']} · relaciones: {len(relations)} · "
        f"paradas: {len(stops)} · puntos elegidos: {len(reference_stops)}"
    )
    print(f"Establecimientos conservados: {len(records)} · descartados: {len(rejected_sources) + len(rejected_classification)}")
    for name, path in paths.items():
        print(f"{name}: {path}")
    return paths


def main():
    args = parse_args()
    try:
        run(args)
    except Exception as error:
        if args.verbose:
            traceback.print_exc()
        else:
            print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
