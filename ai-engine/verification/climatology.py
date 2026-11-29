"""
Per-city, day-of-year climatology lookup helper.
Climatology JSON is generated from Open-Meteo historical archive API
via experiments/fetch_climatology.py.
"""
import json
import os
from datetime import datetime, timezone
from typing import Optional

_CLIMATOLOGY_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "climatology.json",
)
_cache: Optional[dict] = None


def load_climatology(path: str = _CLIMATOLOGY_PATH) -> dict:
    global _cache
    if _cache is not None:
        return _cache
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            _cache = json.load(f)
        return _cache
    return {}


def get_city_doy_climatology(
    city: Optional[str],
    dt: Optional[datetime] = None,
    path: str = _CLIMATOLOGY_PATH,
) -> Optional[dict]:
    """
    Return {"mean": float, "std": float, "min": float, "max": float}
    for the given city and day-of-year (1..366), or None if unavailable.
    """
    if not city:
        return None
    data = load_climatology(path)
    if not data:
        return None
    doy = str((dt or datetime.now(timezone.utc)).timetuple().tm_yday)
    city_key = city.strip().lower()
    for k, v in data.items():
        if k.lower() == city_key:
            return v.get(doy)
    return None
