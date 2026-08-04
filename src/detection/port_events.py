async def query(conn) -> list[dict]:
    rows = await conn.fetch(
        """
        WITH latest_two AS (
            SELECT mmsi, time, location,
                   ROW_NUMBER() OVER (PARTITION BY mmsi ORDER BY time DESC) AS rn
            FROM positions
            WHERE time >= NOW() - INTERVAL '10 minutes'
              AND location IS NOT NULL
        ),
        current_pos AS (SELECT mmsi, location FROM latest_two WHERE rn = 1),
        prev_pos    AS (SELECT mmsi, location FROM latest_two WHERE rn = 2)
        SELECT
            c.mmsi,
            pt.id   AS port_id,
            pt.name AS port_name,
            CASE
                WHEN ST_Covers(pt.boundary, c.location) THEN 'port_entry'
                ELSE 'port_exit'
            END AS event_type
        FROM current_pos c
        JOIN prev_pos p ON c.mmsi = p.mmsi
        CROSS JOIN ports pt
        WHERE (
            ST_Covers(pt.boundary, c.location) AND NOT ST_Covers(pt.boundary, p.location)
            OR
            NOT ST_Covers(pt.boundary, c.location) AND ST_Covers(pt.boundary, p.location)
        )
        """
    )
    return [dict(r) for r in rows]


def detect(rows: list[dict]) -> list[dict]:
    anomalies = []
    for row in rows:
        verb = "entered" if row["event_type"] == "port_entry" else "exited"
        anomalies.append({
            "mmsi": row["mmsi"],
            "anomaly_type": row["event_type"],
            "severity": "low",
            "description": f"Vessel {verb} {row['port_name']}",
            "metadata": {
                "port_id": row["port_id"],
                "port_name": row["port_name"],
            },
        })
    return anomalies
