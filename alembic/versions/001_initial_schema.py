"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-06-10

"""
from typing import Sequence, Union
from alembic import op

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")

    op.execute("""
        CREATE TABLE IF NOT EXISTS vessels (
            mmsi          VARCHAR(9) PRIMARY KEY,
            name          VARCHAR(255),
            vessel_type   INTEGER,
            flag          VARCHAR(3),
            length        FLOAT,
            width         FLOAT,
            imo           VARCHAR(20),
            callsign      VARCHAR(20),
            first_seen    TIMESTAMPTZ DEFAULT NOW(),
            last_seen     TIMESTAMPTZ DEFAULT NOW(),
            last_position GEOGRAPHY(POINT, 4326)
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS ports (
            id          SERIAL PRIMARY KEY,
            name        VARCHAR(255) NOT NULL,
            country     VARCHAR(3),
            locode      VARCHAR(10),
            boundary    GEOGRAPHY(POLYGON, 4326) NOT NULL
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS anomalies (
            id           SERIAL PRIMARY KEY,
            mmsi         VARCHAR(9) REFERENCES vessels(mmsi),
            anomaly_type VARCHAR(50) NOT NULL,
            severity     VARCHAR(10) NOT NULL,
            description  TEXT,
            detected_at  TIMESTAMPTZ DEFAULT NOW(),
            metadata     JSONB
        )
    """)

    op.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            time       TIMESTAMPTZ NOT NULL,
            mmsi       VARCHAR(9) NOT NULL,
            lat        DOUBLE PRECISION NOT NULL,
            lon        DOUBLE PRECISION NOT NULL,
            speed      FLOAT,
            heading    FLOAT,
            course     FLOAT,
            status     INTEGER,
            location   GEOGRAPHY(POINT, 4326)
        )
    """)

    op.execute("SELECT create_hypertable('positions', 'time', if_not_exists => TRUE)")
    op.execute("CREATE INDEX IF NOT EXISTS positions_mmsi_time_idx ON positions (mmsi, time DESC)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS anomalies")
    op.execute("DROP TABLE IF EXISTS positions")
    op.execute("DROP TABLE IF EXISTS ports")
    op.execute("DROP TABLE IF EXISTS vessels")
