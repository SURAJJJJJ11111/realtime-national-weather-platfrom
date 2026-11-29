-- ============================================================
-- National Weather Intelligence Platform — SIH26069
-- Database Initialization Script
-- ============================================================

-- Enable PostGIS (geospatial support)
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Enable pgvector (semantic embedding similarity)
CREATE EXTENSION IF NOT EXISTS vector;

-- Enable TimescaleDB (time-series hypertables for sensor data)
-- TimescaleDB must be in shared_preload_libraries; enabled via image
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Enable uuid generation
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Set search path
SET search_path TO public;

