from config import load_default_config
from routes import build_reference_stops, fetch_route_relations, fetch_stops, ref_matches


def test_ref_matches_includes_variants():
    assert ref_matches("1", "1") is True
    assert ref_matches("1A", "1") is True
    assert ref_matches("2P", "2") is True
    assert ref_matches("10", "1") is False
    assert ref_matches("1A", "1", False) is False


def test_build_reference_stops_creates_origins():
    config = load_default_config()
    config["reference_points"] = [{"name": "Mi punto", "lat": -24.18, "lon": -65.3}]
    origins = build_reference_stops(config)
    assert origins[0]["id"] == "reference/1"
    assert origins[0]["name"] == "Mi punto"
    assert origins[0]["kind"] == "reference"


def test_fetch_route_relations_filters_requested_line(load_fixture, FakeClient):
    config = load_default_config()
    client = FakeClient(load_fixture("overpass_relations.json"))
    relations = fetch_route_relations(client, config)
    assert [relation["ref"] for relation in relations] == ["1", "1A"]
    assert "bus_routes" == client.calls[0][1]


def test_fetch_stops_deduplicates_and_skips_invalid_elements(load_fixture, FakeClient):
    config = load_default_config()
    relations = [{"id": 100}]
    client = FakeClient(load_fixture("overpass_stops.json"))
    stops = fetch_stops(client, config, relations)
    assert [stop["id"] for stop in stops] == ["node/1", "node/2"]
    assert stops[0]["name"] == "Parada A"
    assert stops[1]["name"] == "Parada 2"
