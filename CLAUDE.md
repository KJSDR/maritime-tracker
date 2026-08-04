# HarborWatch — Maritime Vessel Tracking Platform

## Project Overview

A backend system that ingests live AIS (Automatic Identification System) data via WebSocket, processes real-time vessel telemetry from ships worldwide, stores it for geospatial and time-range queries, and exposes a REST + WebSocket API with anomaly detection.

**What is AIS?** Ships are legally required to broadcast their position, speed, heading, and identity. This data is publicly available in real time. HarborWatch turns that raw stream into a queryable, intelligent backend system.

**Why it's interesting:** Real data from day one. Geospatial queries, anomaly detection, streaming ingestion — every layer of this is a backend systems problem worth solving.

---

## CV Goal

This project exists to demonstrate backend competency to hiring managers for junior roles. Every technology choice should be explainable in 2 sentences in an interview. If a technology adds complexity without adding a good story, it's cut.

---

## Deliberate Simplifications

These are things the original spec included that were cut — not because they're wrong, but because they're overkill for this stage. Documented here so future-me understands the reasoning.

### TimescaleDB → plain PostgreSQL
**Why cut:** TimescaleDB's hypertables give automatic time-partitioning and compression — genuinely useful at millions of rows/day. For a CV project, you'll never hit that scale. A regular PostgreSQL table with a composite index on `(mmsi, time DESC)` handles all the time-range queries needed here. Adding a second database engine means learning to explain it, configure it, and debug it. Not worth it.

**What we use instead:** Regular `positions` table in PostgreSQL with an index. Time-range queries with `WHERE time BETWEEN ? AND ?` work fine.

### Celery + Celery Beat → asyncio background task
**Why cut:** Celery is a distributed task queue — it's the right tool when you have multiple worker machines, retry logic, job prioritization, and a team. For a single-machine anomaly detector that runs every 60 seconds, it's a sledgehammer. Celery also requires its own broker config, separate worker process, beat scheduler process — two extra Docker services and a lot of moving parts to explain.

**What we use instead:** A simple `asyncio` periodic loop inside the consumer process. `asyncio.create_task()` schedules the anomaly detection function to run every 60 seconds. Completely honest, completely explainable, and correct for this scale.

### Redis pub/sub → Redis cache only
**Why cut:** Redis pub/sub for anomaly alerting adds an event bus layer with no consumer on the other end (there's no notification service, no email sender, no frontend). It would be infrastructure with nothing attached to it.

**What we use instead:** Redis as a simple key-value cache for latest vessel positions (`vessel:{mmsi}:latest`). Single responsibility, clear purpose, easy to explain.

### Route deviation detector → cut entirely
**Why cut:** The spec itself admitted this was hand-wavy ("compute the median historical corridor... a basic bounding corridor is acceptable"). It would produce a lot of code that doesn't cleanly demonstrate any specific skill and is hard to defend in an interview. The three remaining detectors already demonstrate the pattern.

**Detectors kept:** Speed anomaly, dark vessel, port entry/exit. Three is enough to show the pattern. Port entry/exit specifically demonstrates PostGIS `ST_Contains`, which is the geospatial highlight.

---

## Tech Stack

- **Language:** Python (3.11+)
- **Framework:** FastAPI
- **Database:** PostgreSQL with PostGIS extension
- **Cache:** Redis (latest position cache only)
- **AIS Data Source:** aisstream.io (free WebSocket feed, real live data)
- **Containerization:** Docker + Docker Compose
- **Testing:** pytest
- **Package manager:** pip + requirements.txt

Do not use Django. Do not use SQLAlchemy ORM for raw geospatial queries — use psycopg2 or asyncpg directly where PostGIS SQL is needed. Do not introduce unnecessary dependencies — keep it lean.

---

## Project Structure

```
harborwatch/
├── CLAUDE.md
├── README.md
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
├── .env.example
├── alembic.ini
├── alembic/
│   └── versions/
├── src/
│   ├── main.py                   # FastAPI app entry point
│   ├── config.py                 # Settings via pydantic-settings
│   ├── database.py               # DB connection pools (postgres + redis)
│   ├── ingestion/
│   │   ├── consumer.py           # WebSocket consumer — connects to aisstream.io
│   │   ├── parser.py             # Raw AIS message → normalized Python dataclass
│   │   └── writer.py             # Batch writer → PostgreSQL
│   ├── models/
│   │   ├── vessel.py             # Vessel registry model
│   │   ├── position.py           # Position record model
│   │   ├── anomaly.py            # Anomaly record model
│   │   └── port.py               # Known port boundaries model
│   ├── api/
│   │   ├── router.py             # Registers all routers
│   │   ├── vessels.py            # /vessels endpoints
│   │   ├── positions.py          # /positions endpoints
│   │   ├── anomalies.py          # /anomalies endpoints
│   │   └── stream.py             # WebSocket live stream endpoint
│   ├── detection/
│   │   ├── engine.py             # Anomaly detection orchestrator + asyncio scheduler
│   │   ├── speed.py              # Speed anomaly detector
│   │   ├── dark_vessel.py        # Dark vessel detector (AIS signal loss)
│   │   └── port_events.py        # Port entry/exit detector
│   └── utils/
│       ├── geo.py                # Geospatial helpers (bounding box, distance)
│       └── time.py               # Timestamp helpers
├── tests/
│   ├── conftest.py
│   ├── fixtures/                 # Sample AIS messages for testing
│   ├── test_parser.py
│   ├── test_detection/
│   │   ├── test_speed.py
│   │   ├── test_dark_vessel.py
│   │   └── test_port_events.py
│   └── test_api/
│       ├── test_vessels.py
│       └── test_positions.py
└── scripts/
    └── seed_ports.py             # Seeds known port boundaries into DB
```

---

## Architecture

### Data Flow

```
aisstream.io (WebSocket)
    → AIS Consumer (src/ingestion/consumer.py)
    → Message Parser / Normalizer (src/ingestion/parser.py)
    → Batch Writer (src/ingestion/writer.py)
    └── PostgreSQL + PostGIS  ← vessel registry + port boundaries + position history

Redis
    ← latest vessel position cache (key: vessel:{mmsi}:latest)

asyncio background task (src/detection/engine.py)
    ← polls PostgreSQL on schedule (every 60s)
    → runs anomaly detectors
    → writes anomaly records to PostgreSQL

FastAPI (src/api/)
    → REST endpoints (vessels, positions, anomalies)
    → WebSocket endpoint (live position stream)
    ← reads from PostgreSQL + Redis cache
```

### Core Concepts

**Vessel** — a ship with a unique MMSI (Maritime Mobile Service Identity). Stored in the vessel registry with name, type, flag, dimensions, and last known position.

**Position Record** — a timestamped lat/lon/speed/heading record for a vessel. Append-only. Indexed on `(mmsi, time DESC)` for efficient per-vessel time-range queries.

**Anomaly** — a detected event (speed spike, dark vessel, port entry/exit). Stored with vessel MMSI, anomaly type, severity, timestamp, and a human-readable description.

**Port** — a known port boundary stored as a PostGIS polygon. Used for port entry/exit detection.

### Key Design Decisions

- **PostGIS for geospatial.** Bounding box queries, port boundary containment checks, and distance calculations all use PostGIS. Do not implement these in Python — push them to the database.
- **Redis for latest position cache.** Every incoming position update writes to `vessel:{mmsi}:latest`. The `/vessels` list endpoint reads from Redis, not the DB. Never query PostgreSQL for "what is this vessel's current position" — that's what the cache is for.
- **Batch writes, not per-message inserts.** The AIS stream is high volume. Buffer incoming messages and batch insert every 500ms. Do not insert one row per message.
- **asyncio for background detection.** Anomaly detection runs as a periodic asyncio task, not inline in the ingestion path. Keeps ingestion latency predictable.

---

## Database Schema

### PostgreSQL (with PostGIS)

```sql
-- Vessel registry
CREATE TABLE vessels (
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
);

-- Position history (append-only)
CREATE TABLE positions (
    id         BIGSERIAL PRIMARY KEY,
    time       TIMESTAMPTZ NOT NULL,
    mmsi       VARCHAR(9) NOT NULL REFERENCES vessels(mmsi),
    lat        DOUBLE PRECISION NOT NULL,
    lon        DOUBLE PRECISION NOT NULL,
    speed      FLOAT,
    heading    FLOAT,
    course     FLOAT,
    status     INTEGER,
    location   GEOGRAPHY(POINT, 4326)
);
CREATE INDEX ON positions (mmsi, time DESC);

-- Known port boundaries
CREATE TABLE ports (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    country     VARCHAR(3),
    locode      VARCHAR(10),
    boundary    GEOGRAPHY(POLYGON, 4326) NOT NULL
);

-- Anomaly records
CREATE TABLE anomalies (
    id           SERIAL PRIMARY KEY,
    mmsi         VARCHAR(9) REFERENCES vessels(mmsi),
    anomaly_type VARCHAR(50) NOT NULL,  -- 'speed', 'dark', 'port_entry', 'port_exit'
    severity     VARCHAR(10) NOT NULL,  -- 'low', 'medium', 'high'
    description  TEXT,
    detected_at  TIMESTAMPTZ DEFAULT NOW(),
    metadata     JSONB
);
```

---

## API Endpoints

### Vessels

| Method | Path | Description |
|--------|------|-------------|
| GET | `/vessels` | List vessels with latest position. Supports `?limit=`, `?vessel_type=` |
| GET | `/vessels/{mmsi}` | Vessel detail + metadata + last position |
| GET | `/vessels/{mmsi}/history` | Position history. Requires `?start=` and `?end=` (ISO timestamps) |
| GET | `/vessels/{mmsi}/anomalies` | Anomalies detected for a specific vessel |
| GET | `/vessels/area` | Vessels within bounding box: `?min_lat=&max_lat=&min_lon=&max_lon=` |

### Anomalies

| Method | Path | Description |
|--------|------|-------------|
| GET | `/anomalies` | Recent anomalies across all vessels. Supports `?type=`, `?severity=`, `?limit=` |
| GET | `/anomalies/{id}` | Single anomaly detail |

### Ports

| Method | Path | Description |
|--------|------|-------------|
| GET | `/ports` | List known ports |
| GET | `/ports/{id}/vessels` | Vessels currently within port boundary (PostGIS containment query) |

### Stream

| Method | Path | Description |
|--------|------|-------------|
| WS | `/stream` | WebSocket — streams live position updates in real time |
| WS | `/stream?mmsi={mmsi}` | WebSocket filtered to a single vessel |

### System

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check — DB connectivity, Redis, ingestion consumer status |
| GET | `/stats` | Ingestion stats — messages/sec, total vessels seen, uptime |

---

## AIS Ingestion

### Connecting to aisstream.io

```python
# src/ingestion/consumer.py
import websockets
import json

AIS_STREAM_URL = "wss://stream.aisstream.io/v0/stream"

async def connect_and_consume(api_key: str, on_message):
    async with websockets.connect(AIS_STREAM_URL) as ws:
        subscribe_msg = {
            "APIKey": api_key,
            "BoundingBoxes": [[[-90, -180], [90, 180]]]  # global
        }
        await ws.send(json.dumps(subscribe_msg))
        async for raw in ws:
            msg = json.loads(raw)
            await on_message(msg)
```

Sign up at aisstream.io for a free API key. Store it in `.env` as `AIS_STREAM_API_KEY`. Never hardcode it.

### Message Types to Handle

- `PositionReport` — lat, lon, speed, heading, MMSI. Most common, handle first.
- `ShipStaticData` — vessel name, type, dimensions, flag. Use to populate vessel registry.
- `StandardSearchAndRescueAircraftReport` — skip

### Normalization

All incoming messages must be normalized to internal dataclasses before any processing. Never pass raw AIS dicts through the system. Validate: MMSI is 9 digits, lat is -90 to 90, lon is -180 to 180, speed is 0 to 102.2 knots (102.3 = not available in AIS spec).

---

## Anomaly Detection

Each detector lives in its own file. `engine.py` orchestrates them and schedules runs via an asyncio periodic task — no Celery, no external broker. Runs every 60 seconds against recent PostgreSQL data.

### Speed Anomaly
Vessel reports a speed change greater than 15 knots between two consecutive position reports within 60 seconds. Indicates bad data or a genuine anomaly worth flagging.

### Dark Vessel
Vessel has not transmitted a position update in more than 30 minutes but was previously active. This is a real maritime security signal — vessels sometimes disable AIS to avoid tracking.

### Port Entry / Exit
Vessel position transitions from outside to inside a known port boundary polygon (or vice versa). Uses PostGIS `ST_Contains(port.boundary, vessel.location)`. Demonstrates pushing geospatial logic into the database where it belongs.

---

## Configuration

All config via environment variables, loaded through `pydantic-settings` in `src/config.py`:

```
# .env.example
DATABASE_URL=postgresql://harborwatch:password@localhost:5432/harborwatch
REDIS_URL=redis://localhost:6379/0
AIS_STREAM_API_KEY=your_key_here
BATCH_WRITE_INTERVAL_MS=500
DETECTION_INTERVAL_SECONDS=60
DARK_VESSEL_THRESHOLD_MINUTES=30
SPEED_ANOMALY_THRESHOLD_KNOTS=15
LOG_LEVEL=INFO
```

Never read `os.environ` directly — always go through the settings object.

---

## Docker Compose

Four services only:

- `db` — PostgreSQL 16 with PostGIS extension
- `redis` — Redis 7
- `api` — FastAPI app (uvicorn), includes the asyncio detection loop
- `consumer` — AIS WebSocket consumer (separate process)

PostGIS must be initialized on first run via an init SQL script. Do not require manual steps.

---

## Testing Strategy

### Unit tests (per detector)
Each anomaly detector gets a test file with:
- At least 3 positive cases (should trigger anomaly)
- At least 2 negative cases (should NOT trigger — avoid false positives)
- Fixture files in `tests/fixtures/` with sample AIS messages

### Parser tests
- Valid PositionReport parses correctly
- Valid ShipStaticData parses correctly
- Invalid MMSI raises validation error
- Out-of-range lat/lon raises validation error
- Missing optional fields handled gracefully

### API tests
- `/vessels` returns list with correct shape
- `/vessels/{mmsi}/history` respects time range params
- `/vessels/area` returns only vessels within bounding box (test with known coords)
- `/health` returns 200 when all services up

### Integration tests
- Consumer connects to aisstream.io and receives at least one message within 10 seconds
- Batch writer flushes to DB within configured interval

---

## Build Order

Build strictly in this order. Do not jump ahead.

### Phase 1 — Foundation (Weeks 1–2)
- [x] Docker Compose with PostgreSQL + PostGIS + Redis
- [x] Alembic migrations for all tables
- [x] `seed_ports.py` script to load major world ports
- [x] AIS consumer connecting to aisstream.io
- [x] Message parser with validation
- [x] Batch writer to PostgreSQL
- [x] `/health` endpoint
- [x] Basic logging throughout

**Milestone:** Real ship positions flowing into your database.

### Phase 2 — Core API (Weeks 3–4)
- [x] Redis cache layer for latest positions
- [x] `GET /vessels` — list from Redis cache
- [x] `GET /vessels/{mmsi}` — detail from PostgreSQL
- [x] `GET /vessels/{mmsi}/history` — time-range query from PostgreSQL
- [x] `GET /vessels/area` — PostGIS bounding box query
- [x] `GET /stats` — ingestion metrics
- [x] Response models with Pydantic

**Milestone:** Queryable API over live maritime data.

### Phase 3 — Intelligence Layer (Weeks 5–7)
- [x] asyncio detection loop in engine.py
- [x] Speed anomaly detector + tests
- [x] Dark vessel detector + tests
- [x] Port entry/exit detector + tests
- [x] `GET /anomalies` endpoint
- [x] `GET /vessels/{mmsi}/anomalies` endpoint

**Milestone:** System detecting real anomalies on live data.

### Phase 4 — Streaming + Polish (Weeks 8–10)
- [x] WebSocket live stream endpoint
- [x] Proper error handling throughout (no bare excepts)
- [x] Full test coverage across all detectors and API routes
- [x] `GET /ports/{id}/vessels` PostGIS containment query
- [ ] README with architecture diagram
- [ ] Performance: confirm API responses < 200ms under normal load

---

## Things Claude Code Should NOT Do

- Do not implement a frontend — this is a backend project, no React, no HTML templates
- Do not use SQLAlchemy ORM for PostGIS queries — write SQL directly
- Do not insert one row per AIS message — always batch writes
- Do not read latest vessel positions from PostgreSQL — use Redis cache
- Do not store the AIS API key anywhere except `.env`
- Do not skip validation on incoming AIS messages — bad data will crash downstream logic
- Do not run anomaly detection inline in the ingestion path — it must run in the asyncio background task
- Do not expose raw database errors to API responses
- Do not add TimescaleDB, Celery, or Redis pub/sub — these were deliberately cut, see Deliberate Simplifications section

---

## Definition of Done for v1

- [ ] AIS consumer running and ingesting live data
- [ ] Vessel registry populated from ShipStaticData messages
- [ ] Position history queryable by MMSI and time range
- [ ] Bounding box query returning vessels via PostGIS
- [ ] All 3 anomaly detectors implemented and tested
- [ ] Anomalies queryable via REST API
- [ ] Redis cache serving latest position list endpoint
- [ ] WebSocket live stream endpoint working
- [ ] `/health` and `/stats` endpoints
- [ ] asyncio detection loop running on schedule
- [ ] Full Docker Compose setup — one command to run everything
- [ ] Test coverage on all detectors and API routes
- [ ] README with architecture diagram and setup instructions
- [ ] No hardcoded credentials anywhere in codebase
