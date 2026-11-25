import csv
import json

from config import load_default_config
from export import export_dataset
from visualize import generate_config_editor


def test_export_dataset_writes_json_and_map(tmp_path):
    config = load_default_config()
    config["output"] = {
        "establishments": str(tmp_path / "establishments.json"),
        "establishments_csv": str(tmp_path / "establishments.csv"),
        "rejected": str(tmp_path / "rejected.json"),
        "metadata": str(tmp_path / "metadata.json"),
        "map": str(tmp_path / "mapa.html"),
        "interface": str(tmp_path / "interfaz.html"),
        "candidates": str(tmp_path / "candidates.json"),
    }
    record = {
        "id": "node/10",
        "name": "Supermercado Central",
        "lat": -24.18,
        "lon": -65.3,
        "address": {"formatted": "Av. Córdoba 123"},
        "category": {"primary": "supermarket"},
        "website": None,
        "phone": None,
        "email": None,
        "rating": None,
        "reviews_count": None,
        "walking": {
            "nearest_stop_id": "node/1",
            "nearest_stop_name": "Parada A",
            "distance_m": 120.0,
            "duration_s": 90.0,
            "duration_min": 1.5,
        },
        "straight_line_m": 100.0,
        "zone": "desirable",
        "priority": 1,
        "classification_reason": "umbral_automatico",
        "rank": 1,
    }
    stops = [{"id": "node/1", "name": "Parada A", "lat": -24.18, "lon": -65.3}]
    rejected = [{"id": "node/12", "name": "Banco", "reason": "excluido_por_tag:amenity=bench"}]

    relations = [{"id": 100, "ref": "1", "name": "Línea 1", "operator": None}]
    paths = export_dataset([record], rejected, stops, config, relations, [], [-24.2, -65.32, -24.16, -65.28])

    assert all(path.exists() for path in paths.values())
    dataset = json.loads(paths["establishments"].read_text(encoding="utf-8"))
    assert dataset["establishments"][0]["name"] == "Supermercado Central"
    assert dataset["metadata"]["counts"] == {"candidates": 1, "kept": 1, "rejected": 1}
    with paths["csv"].open("r", encoding="utf-8-sig", newline="") as handle:
        filas = list(csv.DictReader(handle))
    assert filas[0]["name"] == "Supermercado Central"
    assert filas[0]["zone"] == "desirable"
    map_text = paths["map"].read_text(encoding="utf-8")
    assert "__DATA_JSON__" not in map_text
    assert "L.map('map')" in map_text
    interface_text = paths["interface"].read_text(encoding="utf-8")
    assert "__CANDIDATES_JSON__" not in interface_text
    assert "Interfaz visual de configuración" in interface_text


def test_generate_config_editor_embeds_configuration(tmp_path):
    config = load_default_config()
    output = tmp_path / "editor.html"
    generate_config_editor(config, output)
    text = output.read_text(encoding="utf-8")
    assert "__CONFIG_JSON__" not in text
    assert "Editor de configuración" in text
    assert '"bus_line_ref":"1"' in text
