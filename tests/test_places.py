from config import load_default_config
from places import build_places_query, haversine_m, load_places_from_payload, normalize_and_filter


def test_build_places_query_contains_categories():
    config = load_default_config()
    query = build_places_query(config, [-24.2, -65.3, -24.1, -65.2])
    assert query.startswith("(")
    assert '["shop"="supermarket"]' in query
    assert "out center tags;" in query


def test_haversine_returns_zero_for_same_point():
    assert haversine_m(-24.18, -65.3, -24.18, -65.3) == 0


def test_normalize_and_filter_applies_categories_and_exclusions(load_fixture):
    config = load_default_config()
    payload = load_fixture("overpass_places.json")
    places, rejected = normalize_and_filter(payload["elements"], config)
    assert [place["name"] for place in places] == ["Supermercado Central", "Banco Prueba"]
    assert places[0]["address"]["formatted"] == "Av. Córdoba 123"
    assert places[0]["category"]["primary"] == "supermarket"
    reasons = {item["id"]: item["reason"] for item in rejected}
    assert reasons["node/12"].startswith("excluido_por_tag:amenity=bench")
    assert reasons["node/13"] == "sin_nombre_o_coordenadas"


def test_load_places_from_payload_accepts_wrapped_payload(load_fixture):
    config = load_default_config()
    places, rejected = load_places_from_payload(load_fixture("overpass_places.json"), config)
    assert len(places) == 2
    assert len(rejected) == 2
