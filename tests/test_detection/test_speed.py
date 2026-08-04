from datetime import datetime, timezone, timedelta

from src.detection.speed import detect

_NOW = datetime(2026, 6, 17, 12, 0, 0, tzinfo=timezone.utc)
_THRESHOLD = 15.0


def _row(mmsi, speed, prev_speed, seconds_apart=30):
    return {
        "mmsi": mmsi,
        "time": _NOW,
        "speed": speed,
        "prev_speed": prev_speed,
        "prev_time": _NOW - timedelta(seconds=seconds_apart),
    }


class TestSpeedDetect:
    def test_large_jump_triggers_anomaly(self):
        result = detect([_row("123456789", 25.0, 5.0)], _THRESHOLD)
        assert len(result) == 1
        assert result[0]["anomaly_type"] == "speed"
        assert result[0]["mmsi"] == "123456789"

    def test_high_severity_for_very_large_jump(self):
        result = detect([_row("123456789", 40.0, 5.0)], _THRESHOLD)  # 35 kn > 2x threshold
        assert result[0]["severity"] == "high"

    def test_medium_severity_for_moderate_jump(self):
        result = detect([_row("123456789", 22.0, 5.0)], _THRESHOLD)  # 17 kn, just over threshold
        assert result[0]["severity"] == "medium"

    def test_small_change_no_trigger(self):
        result = detect([_row("123456789", 12.0, 10.0)], _THRESHOLD)  # 2 kn delta
        assert result == []

    def test_change_at_threshold_no_trigger(self):
        result = detect([_row("123456789", 15.0, 0.0)], _THRESHOLD)  # exactly 15 kn = not exceeded
        assert result == []

    def test_multiple_vessels_detected_independently(self):
        rows = [
            _row("111111111", 25.0, 5.0),   # should trigger
            _row("222222222", 12.0, 10.0),  # should not
            _row("333333333", 30.0, 0.0),   # should trigger
        ]
        result = detect(rows, _THRESHOLD)
        assert len(result) == 2
        mmsis = {r["mmsi"] for r in result}
        assert "111111111" in mmsis
        assert "333333333" in mmsis
