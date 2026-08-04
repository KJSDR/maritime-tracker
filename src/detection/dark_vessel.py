from datetime import datetime, timezone


async def query(conn) -> list[dict]:
    rows = await conn.fetch(
        """
        SELECT mmsi, MAX(time) AS last_seen
        FROM positions
        WHERE time >= NOW() - INTERVAL '4 hours'
        GROUP BY mmsi
        """
    )
    return [dict(r) for r in rows]


def detect(rows: list[dict], threshold_minutes: int, now: datetime = None) -> list[dict]:
    if now is None:
        now = datetime.now(timezone.utc)
    anomalies = []
    for row in rows:
        silent_minutes = (now - row["last_seen"]).total_seconds() / 60
        if silent_minutes <= threshold_minutes:
            continue
        anomalies.append({
            "mmsi": row["mmsi"],
            "anomaly_type": "dark",
            "severity": "high",
            "description": f"No AIS signal for {silent_minutes:.0f} minutes",
            "metadata": {
                "last_seen": row["last_seen"].isoformat(),
                "silent_minutes": round(silent_minutes),
            },
        })
    return anomalies
