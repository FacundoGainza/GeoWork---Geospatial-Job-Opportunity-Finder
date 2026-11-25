import json

from config import ROOT

TEMPLATE_PATH = ROOT / "web" / "result_template.html"
EDITOR_TEMPLATE_PATH = ROOT / "web" / "config_editor.html"
INTERFACE_TEMPLATE_PATH = ROOT / "web" / "interfaz_template.html"


def _json_for_script(value):
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _jsonable(value):
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if hasattr(value, "item"):
        return value.item()
    return value


def generate_map(dataset, config, route_geometry, output_path):
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    html = template.replace("__DATA_JSON__", _json_for_script(_jsonable(dataset)))
    html = html.replace("__CONFIG_JSON__", _json_for_script(_jsonable(config)))
    html = html.replace("__ROUTE_JSON__", _json_for_script(_jsonable(route_geometry)))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def generate_config_editor(config, output_path):
    template = EDITOR_TEMPLATE_PATH.read_text(encoding="utf-8")
    html = template.replace("__CONFIG_JSON__", _json_for_script(_jsonable(config)))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def generate_interface(dataset, config, route_geometry, output_path):
    template = INTERFACE_TEMPLATE_PATH.read_text(encoding="utf-8")
    html = template.replace("__CONFIG_JSON__", _json_for_script(_jsonable(config)))
    html = html.replace(
        "__CANDIDATES_JSON__",
        _json_for_script(_jsonable(dataset.get("candidates", dataset["establishments"]))),
    )
    html = html.replace("__STOPS_JSON__", _json_for_script(_jsonable(dataset["stops"])))
    html = html.replace("__ROUTE_JSON__", _json_for_script(_jsonable(route_geometry)))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path
