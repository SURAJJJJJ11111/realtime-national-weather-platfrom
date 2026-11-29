"""Initial schema — all tables for NWIP SIH26069

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-20

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import geoalchemy2
from pgvector.sqlalchemy import Vector

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── extensions (idempotent) ─────────────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    # TimescaleDB loaded via shared_preload_libraries in the Docker image
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE")

    # ── users ───────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("username", sa.String(100), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(200)),
        sa.Column("role", sa.String(30), nullable=False, server_default="citizen"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("is_verified", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("phone", sa.String(20)),
        sa.Column("reliability_score", sa.String(10), nullable=False, server_default="0.5"),
        sa.Column("report_count", sa.String(10), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("last_login", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_username", "users", ["username"])

    # ── locations ───────────────────────────────────────────────────────────
    op.create_table(
        "locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("city", sa.String(150)),
        sa.Column("district", sa.String(150)),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("country", sa.String(100), nullable=False, server_default="India"),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("geom", geoalchemy2.types.Geometry("POINT", srid=4326)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # ── weather_events ──────────────────────────────────────────────────────
    op.create_table(
        "weather_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("city", sa.String(150)),
        sa.Column("district", sa.String(150)),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("geom", geoalchemy2.types.Geometry("POINT", srid=4326)),
        sa.Column("severity", sa.Integer, nullable=False, server_default="1"),
        sa.Column("verification_status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("credibility_score", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("classification_confidence", sa.Float),
        sa.Column("report_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("source_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("event_start", sa.DateTime(timezone=True)),
        sa.Column("event_end", sa.DateTime(timezone=True)),
        sa.Column("risk_level", sa.String(20)),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_weather_events_state", "weather_events", ["state"])
    op.create_index("ix_weather_events_category", "weather_events", ["category"])
    op.create_index("ix_weather_events_status", "weather_events", ["verification_status"])
    op.create_index("ix_weather_events_created_at", "weather_events", ["created_at"])

    # ── weather_reports ─────────────────────────────────────────────────────
    op.create_table(
        "weather_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("weather_events.id", ondelete="SET NULL")),
        sa.Column("reporter_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("category", sa.String(30)),
        sa.Column("city", sa.String(150)),
        sa.Column("district", sa.String(150)),
        sa.Column("state", sa.String(100)),
        sa.Column("latitude", sa.Float),
        sa.Column("longitude", sa.Float),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="citizen"),
        sa.Column("source_id", sa.String(100)),
        sa.Column("photo_url", sa.String(500)),
        sa.Column("video_url", sa.String(500)),
        sa.Column("reported_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("verification_status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("credibility_score", sa.Float),
        sa.Column("classification_confidence", sa.Float),
        sa.Column("is_duplicate", sa.Boolean, server_default="false"),
        sa.Column("duplicate_of_id", postgresql.UUID(as_uuid=True)),
        sa.Column("embedding", Vector(384)),
        sa.Column("is_processed", sa.Boolean, server_default="false"),
        sa.Column("processing_error", sa.Text),
    )
    op.create_index("ix_weather_reports_state", "weather_reports", ["state"])
    op.create_index("ix_weather_reports_status", "weather_reports", ["verification_status"])
    op.create_index("ix_weather_reports_created_at", "weather_reports", ["created_at"])
    op.create_index("ix_weather_reports_source_type", "weather_reports", ["source_type"])
    # pgvector HNSW index for fast approximate nearest-neighbour embedding search
    op.execute("""
        CREATE INDEX ix_weather_reports_embedding
        ON weather_reports
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)

    # ── stations ────────────────────────────────────────────────────────────
    op.create_table(
        "stations",
        sa.Column("id", sa.String(50), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("city", sa.String(150)),
        sa.Column("district", sa.String(150)),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("geom", geoalchemy2.types.Geometry("POINT", srid=4326)),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("firmware_version", sa.String(50)),
        sa.Column("last_seen", sa.DateTime(timezone=True)),
        sa.Column("is_simulated", sa.Boolean, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # ── sensor_readings (TimescaleDB hypertable) ─────────────────────────────
    op.create_table(
        "sensor_readings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("station_id", sa.String(50), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), primary_key=True, nullable=False),
        sa.Column("temperature", sa.Float),
        sa.Column("humidity", sa.Float),
        sa.Column("pressure", sa.Float),
        sa.Column("rain", sa.Boolean),
        sa.Column("rain_mm", sa.Float),
        sa.Column("wind_speed", sa.Float),
        sa.Column("wind_direction", sa.Float),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["station_id"], ["stations.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_sensor_readings_station_time", "sensor_readings",
                    ["station_id", "recorded_at"])
    # Convert to TimescaleDB hypertable (partitioned by recorded_at)
    op.execute("SELECT create_hypertable('sensor_readings', 'recorded_at', if_not_exists => TRUE)")

    # ── weather_api_readings ─────────────────────────────────────────────────
    op.create_table(
        "weather_api_readings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("city", sa.String(150)),
        sa.Column("state", sa.String(100)),
        sa.Column("latitude", sa.Float),
        sa.Column("longitude", sa.Float),
        sa.Column("temperature", sa.Float),
        sa.Column("feels_like", sa.Float),
        sa.Column("humidity", sa.Float),
        sa.Column("pressure", sa.Float),
        sa.Column("wind_speed", sa.Float),
        sa.Column("wind_direction", sa.Float),
        sa.Column("rain_1h", sa.Float),
        sa.Column("weather_condition", sa.String(100)),
        sa.Column("weather_description", sa.String(200)),
        sa.Column("icon_code", sa.String(20)),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("raw_response", sa.Text),
    )
    op.create_index("ix_api_readings_city_time", "weather_api_readings",
                    ["city", "recorded_at"])

    # ── verification_results ─────────────────────────────────────────────────
    op.create_table(
        "verification_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("report_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("weather_reports.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("credibility_score", sa.Float, nullable=False),
        sa.Column("text_score", sa.Float),
        sa.Column("source_reliability_score", sa.Float),
        sa.Column("location_consistency_score", sa.Float),
        sa.Column("physical_plausibility_score", sa.Float),
        sa.Column("outcome", sa.String(30), nullable=False, server_default="pending_review"),
        sa.Column("explanation", sa.Text),
        sa.Column("api_reference_temp", sa.Float),
        sa.Column("api_reference_humidity", sa.Float),
        sa.Column("is_physically_implausible", sa.Boolean, server_default="false"),
        sa.Column("is_location_mismatch", sa.Boolean, server_default="false"),
        sa.Column("reviewed_by_human", sa.Boolean, server_default="false"),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # ── duplicate_matches ────────────────────────────────────────────────────
    op.create_table(
        "duplicate_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("report_a_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("weather_reports.id"), nullable=False),
        sa.Column("report_b_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("weather_reports.id"), nullable=False),
        sa.Column("similarity_score", sa.Float, nullable=False),
        sa.Column("geographic_distance_km", sa.Float),
        sa.Column("time_delta_minutes", sa.Float),
        sa.Column("is_duplicate", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("merge_recommended", sa.Boolean, nullable=False, server_default="false"),
        sa.Column("merged_into_event_id", postgresql.UUID(as_uuid=True)),
        sa.Column("merge_status", sa.String(30), nullable=False, server_default="pending"),
        sa.Column("matched_category", sa.Boolean, server_default="false"),
        sa.Column("evidence_summary", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # ── alerts ───────────────────────────────────────────────────────────────
    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("event_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("weather_events.id", ondelete="SET NULL")),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("severity", sa.String(20), nullable=False, server_default="moderate"),
        sa.Column("state", sa.String(100)),
        sa.Column("district", sa.String(150)),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )

    # ── audit_logs ───────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_role", sa.String(50)),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("target_type", sa.String(50)),
        sa.Column("target_id", sa.String(100)),
        sa.Column("detail", postgresql.JSONB),
        sa.Column("ip_address", sa.String(50)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    # ── model_versions ────────────────────────────────────────────────────────
    op.create_table(
        "model_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("version", sa.String(30), nullable=False),
        sa.Column("algorithm", sa.String(100)),
        sa.Column("file_path", sa.String(500)),
        sa.Column("is_active", sa.Boolean, server_default="false"),
        sa.Column("metrics", postgresql.JSONB),
        sa.Column("training_samples", sa.String(20)),
        sa.Column("trained_at", sa.DateTime(timezone=True)),
        sa.Column("notes", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
    )


def downgrade() -> None:
    op.drop_table("model_versions")
    op.drop_table("audit_logs")
    op.drop_table("alerts")
    op.drop_table("duplicate_matches")
    op.drop_table("verification_results")
    op.drop_table("weather_api_readings")
    op.drop_table("sensor_readings")
    op.drop_table("stations")
    op.drop_table("weather_reports")
    op.drop_table("weather_events")
    op.drop_table("locations")
    op.drop_table("users")
