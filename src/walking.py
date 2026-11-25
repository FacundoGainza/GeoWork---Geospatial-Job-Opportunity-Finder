import hashlib
import json
import time
from datetime import datetime, timezone

import requests

from config import ROOT


class RoutingError(RuntimeError):
    pass


def parse_table_response(payload, stop_batch, place_batch, measure):
    distances = payload.get("distances") or []
    durations = payload.get("durations") or []
    result = {}
    for column, place in enumerate(place_batch):
        best = None
        for row, stop in enumerate(stop_batch):
            try:
                distance = distances[row][column]
                duration = durations[row][column]
            except (IndexError, TypeError):
                continue
            if distance is None or duration is None:
                continue
            primary = (duration / 60) if measure == "duration" else distance
            secondary = distance if measure == "duration" else duration / 60
            candidate = (primary, secondary, distance, duration, stop["id"])
            if best is None or candidate[:2] < best[:2]:
                best = candidate
        if best is not None:
            result[place["id"]] = {
                "distance_m": round(best[2], 1),
                "duration_s": round(best[3], 1),
                "nearest_stop_id": best[4],
            }
    return result


class WalkingClient:
    def __init__(self, settings, cache_enabled=True, user_agent="GeoWork/1.0"):
        self.base_url = settings.get(
            "base_url", "https://routing.openstreetmap.de/routed-foot"
        ).rstrip("/")
        self.url_profile = settings.get("url_profile", "driving")
        self.rate_limit_rps = float(settings.get("rate_limit_rps", 1))
        self.batch_sources = int(settings.get("batch_sources", 10))
        self.batch_destinations = int(settings.get("batch_destinations", 30))
        self.timeout_s = int(settings.get("timeout_s", 60))
        self.cache_ttl_seconds = float(settings.get("cache_ttl_h", 168)) * 3600
        self.cache_enabled = cache_enabled
        self.cache_dir = ROOT / "data" / "raw"
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

    def compute(self, stops, places, measure):
        if not stops or not places:
            return {place["id"]: None for place in places}
        all_results = {}
        stop_offset = 0
        while stop_offset < len(stops):
            stop_batch = stops[stop_offset : stop_offset + self.batch_sources]
            source_indices = list(range(len(stop_batch)))
            place_offset = 0
            while place_offset < len(places):
                place_batch = places[place_offset : place_offset + self.batch_destinations]
                coordinates = [
                    f"{stop['lon']:.5f},{stop['lat']:.5f}" for stop in stop_batch
                ]
                coordinates.extend(
                    f"{place['lon']:.5f},{place['lat']:.5f}" for place in place_batch
                )
                destination_indices = [
                    len(stop_batch) + index for index in range(len(place_batch))
                ]
                url = self._build_url(coordinates, source_indices, destination_indices)
                payload = self._request(url)
                if payload.get("code") != "Ok":
                    raise RoutingError(f"OSRM devolvió código {payload.get('code')}")
                all_results.update(
                    parse_table_response(payload, stop_batch, place_batch, measure)
                )
                place_offset += len(place_batch)
            stop_offset += len(stop_batch)
        return {place["id"]: all_results.get(place["id"]) for place in places}

    def _build_url(self, coordinates, sources, destinations):
        coordinate_string = ";".join(coordinates)
        source_string = ";".join(str(index) for index in sources)
        destination_string = ";".join(str(index) for index in destinations)
        return (
            f"{self.base_url}/table/v1/{self.url_profile}/{coordinate_string}"
            f"?sources={source_string}&destinations={destination_string}"
            "&annotations=distance,duration"
        )

    def _request(self, url):
        cache_path = self._cache_path(url)
        cached = self._read_cache(cache_path)
        if cached is not None:
            return cached
        last_error = None
        for attempt in range(4):
            time.sleep(1 / self.rate_limit_rps)
            try:
                response = self.session.get(url, timeout=self.timeout_s)
                if response.status_code in (429, 500, 502, 503, 504):
                    last_error = RoutingError(f"OSRM devolvió {response.status_code}")
                    time.sleep(min(2 ** attempt, 20))
                    continue
                response.raise_for_status()
                payload = response.json()
                self._write_cache(cache_path, payload)
                return payload
            except (requests.RequestException, ValueError) as error:
                last_error = error
                time.sleep(min(2 ** attempt, 20))
        raise RoutingError(f"No se pudo consultar OSRM: {last_error}")

    def _cache_path(self, url):
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"osrm_table_{digest}.json"

    def _read_cache(self, path):
        if not self.cache_enabled or not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as handle:
                wrapper = json.load(handle)
            cached_at = datetime.fromisoformat(wrapper["cached_at"])
            if (datetime.now(timezone.utc) - cached_at).total_seconds() > self.cache_ttl_seconds:
                return None
            return wrapper["payload"]
        except (KeyError, ValueError, OSError):
            return None

    def _write_cache(self, path, payload):
        if not self.cache_enabled:
            return
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        wrapper = {
            "cached_at": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        with path.open("w", encoding="utf-8") as handle:
            json.dump(wrapper, handle, ensure_ascii=False, indent=2)
