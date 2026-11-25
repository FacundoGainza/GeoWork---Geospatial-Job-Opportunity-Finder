import json

import pytest

from config import deep_merge, load_config, load_default_config, validate_config


def test_deep_merge_preserves_defaults():
    base = {"a": {"x": 1, "y": 2}, "b": 3}
    result = deep_merge(base, {"a": {"y": 9}, "b": 7})
    assert result == {"a": {"x": 1, "y": 9}, "b": 7}
    assert base == {"a": {"x": 1, "y": 2}, "b": 3}


def test_default_config_is_valid():
    config = load_default_config()
    validate_config(config)
    assert config["bus_line_ref"] == "1"


def test_legacy_reference_point_migrates_to_list(tmp_path):
    path = tmp_path / "user_config.json"
    path.write_text(
        json.dumps({"reference_point": {"name": "Mi punto", "lat": -24.18, "lon": -65.3}}),
        encoding="utf-8",
    )
    config = load_config(path)
    assert config["reference_points"][0]["name"] == "Mi punto"
    assert "reference_point" not in config


def test_invalid_thresholds_raise():
    config = load_default_config()
    config["thresholds"]["desirable_value"] = 12
    config["thresholds"]["considerable_value"] = 10
    with pytest.raises(ValueError, match="desirable_value"):
        validate_config(config)
