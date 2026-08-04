from datetime import datetime, timezone, timedelta

from src.detection.dark_vessel import detect

_NOW = datetime(2026, 6, 17, 12, 0, 0, tzinfo=timezone.utc)
_THRESHOLD = 30


def _row(mmsi, minutes_ago):
    return {"mmsi": mmsi, "last_seen": _NOW - timedelta(minutes=minutes_ago)}


class TestDarkVesselDetect:
    def test_long_silent_vessel_triggers(self):
        result = detect([_row("123456789", 45)], _THRESHOLD, now=_NOW)
        assert len(result) == 1
        assert result[0]["anomaly_type"] == "dark"
        assert result[0]["mmsi"] == "123456789"

    def test_very_long_silence_triggers(self):
        result = detect([_row("123456789", 120)], _THRESHOLD, now=_NOW)
        assert len(result) == 1

    def test_recently_active_no_trigger(self):
        result = detect([_row("123456789", 10)], _THRESHOLD, now=_NOW)
        assert result == []

    def test_exactly_at_threshold_no_trigger(self):
        result = detect([_row("123456789", 30)], _THRESHOLD, now=_NOW)
        assert result == []  # must EXCEED threshold, not equal

    def test_multiple_silent_vessels_all_detected(self):
        rows = [_row("111111111", 60), _row("222222222", 45)]
        result = detect(rows, _THRESHOLD, now=_NOW)
        assert len(result) == 2

    def test_mixed_active_and_silent(self):
        rows = [_row("111111111", 5), _row("222222222", 90)]
        result = detect(rows, _THRESHOLD, now=_NOW)
        assert len(result) == 1
        assert result[0]["mmsi"] == "222222222"
