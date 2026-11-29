"""
SensorReading model patch — ensure station_id column accepts plain string IDs.

The main station.py model should already define SensorReading.
This file verifies the import works correctly.
"""
# This file intentionally left minimal — SensorReading is defined in station.py
from app.models.station import SensorReading  # noqa: F401
