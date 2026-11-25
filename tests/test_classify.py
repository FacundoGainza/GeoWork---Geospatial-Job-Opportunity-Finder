from classify import build_candidates, build_dataset, classify_one, point_in_polygon
from config import load_default_config


def make_place(identifier, lat=-24.18, lon=-65.3):
    return {
        "id": identifier,
        "osm_type": "node",
        "osm_id": 10,
        "name": identifier,
        "lat": lat,
        "lon": lon,
        "address": {"formatted": None},
        "category": {"primary": "shop"},
        "website": None,
        "phone": None,
        "email": None,
        "raw_tags": {},
    }


def make_walking(duration_s, distance_m=500, stop_id="node/1"):
    return {
        "distance_m": distance_m,
        "duration_s": duration_s,
        "nearest_stop_id": stop_id,
    }


def test_build_candidates_keeps_rejected_items_with_walking():
    config = load_default_config()
    places = [make_place("node/1"), make_place("node/2")]
    walking = {"node/1": make_walking(60), "node/2": make_walking(900)}
    candidates = build_candidates(places, walking, config)
    assert [item["id"] for item in candidates] == ["node/1", "node/2"]
    assert candidates[0]["walking"]["duration_min"] == 1.0
    assert candidates[1]["walking"]["duration_min"] == 15.0


def test_build_dataset_applies_thresholds_and_ranks():
    config = load_default_config()
    config["thresholds"] = {"measure": "duration", "desirable_value": 5, "considerable_value": 10}
    places = [
        make_place("node/1"),
        make_place("node/2"),
        make_place("node/3"),
    ]
    walking = {
        "node/1": make_walking(420),
        "node/2": make_walking(240),
        "node/3": make_walking(700),
    }
    stops = [{"id": "node/1", "name": "Parada A", "lat": -24.18, "lon": -65.3}]
    records, rejected = build_dataset(places, walking, config, stops)
    assert [record["zone"] for record in records] == ["desirable", "considerable"]
    assert [record["rank"] for record in records] == [1, 2]
    assert records[0]["walking"]["nearest_stop_name"] == "Parada A"
    assert rejected == [{"id": "node/3", "name": "node/3", "reason": "fuera_de_umbral"}]


def test_classify_one_prioritizes_overrides_and_manual_zones():
    config = load_default_config()
    config["overrides"] = {"node/1": "excluded"}
    config["manual_zones"] = [
        {
            "type": "circle",
            "class": "excluded",
            "lat": -24.19,
            "lon": -65.31,
            "radius_m": 200,
        }
    ]
    assert classify_one(make_place("node/1"), make_walking(60), config) == ("excluded", "override_manual")
    assert classify_one(
        make_place("node/2", -24.1901, -65.3101), make_walking(480), config
    ) == ("excluded", "zona_manual")
    assert classify_one(make_place("node/3", -24.2, -65.4), make_walking(480), config)[0] == "considerable"
    assert classify_one(make_place("node/4"), None, config) == ("excluded", "sin_ruta_peatonal")


def test_point_in_polygon():
    polygon = [[0, 0], [0, 2], [2, 2], [2, 0]]
    assert point_in_polygon(1, 1, polygon) is True
    assert point_in_polygon(3, 1, polygon) is False
