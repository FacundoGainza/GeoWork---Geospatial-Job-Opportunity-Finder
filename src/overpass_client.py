import hashlib
import json
import time
from datetime import datetime, timezone

import requests

from config import ROOT


class OverpassError(RuntimeError):
    pass


class OverpassClient:
    def __init__(self, settings, cache_enabled=True, user_agent="GeoWork/1.0"):
        self.endpoint = settings.get("endpoint", "https://overpass-api.de/api/interpreter")
        self.timeout_s = int(settings.get("timeout_s", 60))
        self.maxsize_mb = int(settings.get("maxsize_mb", 256))
        self.cache_ttl_seconds = float(settings.get("cache_ttl_h", 168)) * 3600
        self.cache_enabled = cache_enabled
        self.cache_dir = ROOT / "data" / "raw"
        self.user_agent = user_agent
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent})

    def build_query(self, statements):
        return (
            f"[out:json][timeout:{self.timeout_s}][maxsize:{self.maxsize_mb * 1024 * 1024}];"
            f"{statements.strip()}"
        )

    def query(self, statements, cache_label="overpass"):
        query = self.build_query(statements)
        cache_path = self._cache_path(query, cache_label)
        cached = self._read_cache(cache_path)
        if cached is not None:
            return cached

        last_error = None
        for attempt in range(4):
            try:
                response = self.session.post(
                    self.endpoint,
                    data={"data": query},
                    timeout=self.timeout_s + 30,
                )
                if response.status_code in (429, 504):
                    last_error = OverpassError(
                        f"Overpass devolvió {response.status_code} en el intento {attempt + 1}"
                    )
                    time.sleep(min(2 ** attempt, 20))
                    continue
                response.raise_for_status()
                payload = response.json()
                remark = payload.get("remark")
                if remark and ("runtime error" in remark.lower() or "timed out" in remark.lower()):
                    raise OverpassError(f"Overpass truncó la consulta: {remark}")
                if not isinstance(payload.get("elements"), list):
                    raise OverpassError("Respuesta Overpass sin elementos")
                self._write_cache(cache_path, payload)
                time.sleep(1)
                return payload
            except (requests.RequestException, ValueError) as error:
                last_error = error
                time.sleep(min(2 ** attempt, 20))

        raise OverpassError(f"No se pudo consultar Overpass: {last_error}")

    def _cache_path(self, query, label):
        digest = hashlib.sha256(f"{self.endpoint}|{query}".encode("utf-8")).hexdigest()[:20]
        safe_label = "".join(character if character.isalnum() else "_" for character in label)
        return self.cache_dir / f"overpass_{safe_label}_{digest}.json"

    def _read_cache(self, path):
        if not self.cache_enabled or not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as handle:
                wrapper = json.load(handle)
            cached_at = datetime.fromisoformat(wrapper["cached_at"])
            age = (datetime.now(timezone.utc) - cached_at).total_seconds()
            if age > self.cache_ttl_seconds:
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
