async def query(conn) -> list[dict]:
    rows = await conn.fetch(
        """
        WITH ranked AS (
            SELECT mmsi, time, speed,
                   LAG(speed) OVER (PARTITION BY mmsi ORDER BY time) AS prev_speed,
                   LAG(time)  OVER (PARTITION BY mmsi ORDER BY time) AS prev_time
            FROM positions
            WHERE time >= NOW() - INTERVAL '5 minutes'
              AND speed IS NOT NULL
        )
        SELECT mmsi, time, speed, prev_speed, prev_time
        FROM ranked
        WHERE prev_speed IS NOT NULL
          AND EXTRACT(EPOCH FROM (time - prev_time)) <= 60
        """
    )
    return [dict(r) for r in rows]


def detect(rows: list[dict], threshold_knots: float) -> list[dict]:
    anomalies = []
    for row in rows:
        delta = abs(row["speed"] - row["prev_speed"])
        if delta <= threshold_knots:
            continue
        seconds = (row["time"] - row["prev_time"]).total_seconds()
        anomalies.append({
            "mmsi": row["mmsi"],
            "anomaly_type": "speed",
            "severity": "high" if delta > threshold_knots * 2 else "medium",
            "description": f"Speed changed {delta:.1f} kn in {seconds:.0f}s",
            "metadata": {
                "delta_knots": round(delta, 1),
                "from_knots": row["prev_speed"],
                "to_knots": row["speed"],
                "interval_seconds": round(seconds),
            },
        })
    return anomalies
