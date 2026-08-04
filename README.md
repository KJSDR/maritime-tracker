# HarborWatch

A real-time maritime vessel tracking backend. Ingests live AIS (Automatic Identification System) data from ships worldwide via WebSocket, stores position history in PostgreSQL with PostGIS, caches latest positions in Redis, and runs anomaly detection on a 60-second asyncio loop.

**AIS** is the tracking system ships are legally required to broadcast — position, speed, heading, identity. HarborWatch consumes that public real-time feed and turns it into a queryable API backed by real geospatial data.

---

## Architecture

```
aisstream.io WebSocket (live AIS feed)
        │
        ▼
┌───────────────────────┐
│  AIS Consumer         │  validates & normalises raw AIS messages
│  src/ingestion/       │  batch-inserts to PostgreSQL every 500ms
└──────────┬────────────┘
           │ asyncpg bulk insert          ┌──────────────────────┐
           ▼                              │  Redis 7             │
┌───────────────────────┐    write on ──►│                      │
│  PostgreSQL 16        │  every update  │  vessel:{mmsi}:latest│
│  + PostGIS            │                │  (O(1) latest-pos    │
│                       │                │   lookup per vessel) │
│  vessels              │                └──────────────────────┘
│  positions            │
│  anomalies            │◄──────────────────────────────────────┐
│  ports                │                                        │
└──────────┬────────────┘                                        │
           │                                                      │
           │  ┌────────────────────────────────────┐             │
           └─►│  Detection Engine                  │─────────────┘
              │  src/detection/engine.py           │  writes anomalies
              │                                    │
              │  • speed anomaly   (SQL LAG window)│
              │  • dark vessel     (silence > 30m) │  asyncio.create_task
              │  • port entry/exit (ST_Covers)     │  runs every 60 seconds
              └────────────────────────────────────┘

┌───────────────────────┐
│  FastAPI              │
│  src/api/             │
│                       │
│  GET  /vessels        │◄── Redis (latest position list)
│  GET  /vessels/{mmsi} │◄── PostgreSQL
│  GET  /vessels/area   │◄── PostgreSQL + PostGIS ST_MakeEnvelope
│  GET  /anomalies      │◄── PostgreSQL
│  GET  /ports/{id}/    │◄── PostgreSQL + PostGIS ST_Covers
│       vessels         │
│  WS   /stream         │◄── Redis + asyncio broadcast
│  GET  /health /stats  │
└───────────────────────┘
```

---

## Tech Stack

| Layer | Technology | Why |
|---|---|---|
| Language | Python 3.11 | Async-first, strong ecosystem for data pipelines |
| API framework | FastAPI | Native async, automatic OpenAPI docs, Pydantic validation |
| Database | PostgreSQL 16 + PostGIS | Geospatial queries pushed into the database where they belong |
| Cache | Redis 7 | Latest vessel position per MMSI — O(1) lookup, no Postgres hit |
| AIS feed | aisstream.io | Free WebSocket feed of real global AIS data |
| Containerisation | Docker + Docker Compose | One command to run everything |
| Migrations | Alembic | Schema versioning |
| Testing | pytest + pytest-asyncio | Async-compatible test suite |

---

## Key Design Decisions

**Batch writes, not per-message inserts.** AIS is high-volume — a global feed sends hundreds of messages per second. Buffering and bulk-inserting every 500ms keeps DB write pressure low without losing data.

**Redis for latest positions.** `GET /vessels` is the hot read path. Each incoming position update writes to `vessel:{mmsi}:latest` in Redis. The list endpoint reads from there — never from Postgres. O(1) per vessel, no table scans.

**PostGIS for all geospatial logic.** Bounding box queries (`ST_MakeEnvelope`), port containment checks (`ST_Covers`), and geography calculations run inside the database. Python never does coordinate math.

**asyncio for anomaly detection, not Celery.** A periodic `asyncio.create_task()` loop is correct for a single-machine scheduler with no retry requirements. Celery would add a broker process, a worker process, and a beat process — three extra services to explain for a task that runs every 60 seconds.

---

## Setup

### Prerequisites
- Docker + Docker Compose
- Free API key from [aisstream.io](https://aisstream.io)

### Run

```bash
cp .env.example .env
# Set AIS_STREAM_API_KEY=your_key_here in .env

docker compose up --build
```

API: `http://localhost:8001`
Interactive docs: `http://localhost:8001/docs`

Migrations run automatically on startup. Port boundaries are seeded on first boot.

---

## API Reference1

### Vessels

```bash
GET /vessels                                         # list from Redis cache
GET /vessels?vessel_type=70                          # filter by AIS vessel type code
GET /vessels/{mmsi}                                  # vessel detail from PostgreSQL
GET /vessels/{mmsi}/history?start=&end=              # position history (ISO timestamps)
GET /vessels/{mmsi}/anomalies                        # anomalies for one vessel
GET /vessels/area?min_lat=&max_lat=&min_lon=&max_lon=  # PostGIS bounding box query
```

### Anomalies

```bash
GET /anomalies                    # recent anomalies, all vessels
GET /anomalies?type=speed         # filter: speed | dark | port_entry | port_exit
GET /anomalies?severity=high      # filter: low | medium | high
GET /anomalies/{id}               # single anomaly detail
```

### Ports

```bash
GET /ports                        # known port boundaries
GET /ports/{id}/vessels           # vessels currently inside port (ST_Covers)
```

### Stream

```bash
WS /stream                        # live positions, all vessels
WS /stream?mmsi={mmsi}           # live positions, one vessel
```

### System

```bash
GET /health                       # DB + Redis connectivity
GET /stats                        # vessel count, cache size, uptime
```

---

## Example Queries

```bash
# Vessels in the English Channel right now
curl 'http://localhost:8001/vessels/area?min_lat=48&max_lat=52&min_lon=-5&max_lon=5'

# High-severity anomalies
curl 'http://localhost:8001/anomalies?severity=high&limit=10'

# Position history for a vessel
curl 'http://localhost:8001/vessels/123456789/history?start=2026-07-10T00:00:00Z&end=2026-07-10T06:00:00Z'

# Vessels near Rotterdam
curl 'http://localhost:8001/vessels/area?min_lat=51.8&max_lat=52.1&min_lon=4.0&max_lon=4.6'

# Live WebSocket stream (browser console)
const ws = new WebSocket('ws://localhost:8001/stream');
ws.onmessage = e => console.log(JSON.parse(e.data));
```

---

## Anomaly Detection

Three detectors run as an asyncio background task every 60 seconds. Anomalies are deduplicated — same vessel, same type, within 1 hour = skipped.

| Detector | Logic | Severity |
|---|---|---|
| Speed | Speed delta > 15 knots between consecutive reports within 60s (SQL `LAG` window) | medium / high |
| Dark vessel | No AIS signal for > 30 minutes from a vessel active in the last 4 hours | high |
| Port entry/exit | Vessel crosses a port boundary polygon (`ST_Covers` transition check) | low |

---

## Running Tests

```bash
python -m pytest tests/ -v
```

Tests cover:
- `tests/test_detection/` — detector logic (pure unit tests, no DB required)
- `tests/test_api/` — API endpoints with mocked dependencies

---

## Project Structure

```
src/
├── main.py              # FastAPI app, /health, /stats, detection loop startup
├── config.py            # All config via environment variables (pydantic-settings)
├── database.py          # asyncpg pool + aioredis connection
├── ingestion/
│   ├── consumer.py      # WebSocket connection to aisstream.io with retry backoff
│   ├── parser.py        # Raw AIS dict → typed dataclass with validation
│   └── writer.py        # Batch insert every 500ms + Redis cache update
├── detection/
│   ├── engine.py        # asyncio scheduler — runs all detectors, writes anomalies
│   ├── speed.py         # Speed delta anomaly (SQL window function)
│   ├── dark_vessel.py   # AIS silence detector
│   └── port_events.py   # Port entry/exit via PostGIS ST_Covers
├── api/
│   ├── vessels.py       # /vessels routes
│   ├── anomalies.py     # /anomalies routes
│   ├── ports.py         # /ports routes
│   └── stream.py        # WebSocket /stream endpoint
└── models/              # Pydantic response schemas
```
