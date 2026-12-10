"""
Per-city, day-of-year climatology lookup helper.
Supports Open-Meteo historical archive (ai-engine/data/climatology.json)
and NASA POWER historical archive (ai-engine/data/nasa_power_climatology.json).
"""
import json
import os
from datetime import datetime, timezone
from typing import Optional

_DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
)
_CLIMATOLOGY_PATH = os.path.join(_DATA_DIR, "climatology.json")
_NASA_CLIMATOLOGY_PATH = os.path.join(_DATA_DIR, "nasa_power_climatology.json")

_cache: dict[str, dict] = {}

_CITY_ALIASES = {
    "bangalore": "bengaluru",
    "bengaluru": "bangalore",
    "new delhi": "delhi",
}


def load_climatology(path: str = _CLIMATOLOGY_PATH) -> dict:
    if path in _cache:
        return _cache[path]
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            _cache[path] = json.load(f)
        return _cache[path]
    return {}


def load_nasa_climatology(path: str = _NASA_CLIMATOLOGY_PATH) -> dict:
    return load_climatology(path)


def _lookup_city(data: dict, city: str, doy: str) -> Optional[dict]:
    city_key = city.strip().lower()
    candidates = [city_key]
    if city_key in _CITY_ALIASES:
        candidates.append(_CITY_ALIASES[city_key])
    for cand in candidates:
        for k, v in data.items():
            if k.lower() == cand:
                return v.get(doy)
    return None


def get_city_doy_climatology(
    city: Optional[str],
    dt: Optional[datetime] = None,
    path: str = _CLIMATOLOGY_PATH,
) -> Optional[dict]:
    """
    Return {"mean": float, "std": float, "min": float, "max": float}
    for the given city and day-of-year (1..366) from Open-Meteo, or None if unavailable.
    """
    if not city:
        return None
    data = load_climatology(path)
    if not data:
        return None
    doy = str((dt or datetime.now(timezone.utc)).timetuple().tm_yday)
    return _lookup_city(data, city, doy)


def get_nasa_city_doy_climatology(
    city: Optional[str],
    dt: Optional[datetime] = None,
    path: str = _NASA_CLIMATOLOGY_PATH,
) -> Optional[dict]:
    """
    Return NASA POWER per-city / day-of-year climatology dict, or None if unavailable.
    """
    return get_city_doy_climatology(city, dt=dt, path=path)


def get_multi_source_doy_climatology(
    city: Optional[str],
    dt: Optional[datetime] = None,
) -> dict[str, Optional[dict]]:
    """Return both Open-Meteo and NASA POWER day-of-year climatology entries."""
    return {
        "open_meteo": get_city_doy_climatology(city, dt=dt),
        "nasa_power": get_nasa_city_doy_climatology(city, dt=dt),
    }
