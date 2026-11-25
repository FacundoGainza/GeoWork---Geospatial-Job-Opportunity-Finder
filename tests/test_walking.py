from walking import parse_table_response


def test_parse_table_response_picks_lowest_duration(load_fixture):
    payload = load_fixture("osrm_table.json")
    stops = [{"id": "node/1"}, {"id": "node/2"}]
    places = [{"id": "node/10"}]
    result = parse_table_response(payload, stops, places, "duration")
    assert result["node/10"] == {
        "distance_m": 300,
        "duration_s": 100,
        "nearest_stop_id": "node/2",
    }


def test_parse_table_response_picks_lowest_distance(load_fixture):
    payload = load_fixture("osrm_table.json")
    stops = [{"id": "node/1"}, {"id": "node/2"}]
    places = [{"id": "node/10"}]
    result = parse_table_response(payload, stops, places, "distance")
    assert result["node/10"]["distance_m"] == 100
    assert result["node/10"]["nearest_stop_id"] == "node/1"


def test_parse_table_response_ignores_missing_values():
    payload = {"distances": [[None]], "durations": [[None]]}
    result = parse_table_response(payload, [{"id": "node/1"}], [{"id": "node/10"}], "duration")
    assert result == {}
