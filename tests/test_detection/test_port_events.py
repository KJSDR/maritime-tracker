from src.detection.port_events import detect


def _row(mmsi, port_name, event_type, port_id=1):
    return {"mmsi": mmsi, "port_id": port_id, "port_name": port_name, "event_type": event_type}


class TestPortEventsDetect:
    def test_entry_event_formatted_correctly(self):
        result = detect([_row("123456789", "Rotterdam", "port_entry")])
        assert len(result) == 1
        assert result[0]["anomaly_type"] == "port_entry"
        assert "Rotterdam" in result[0]["description"]
        assert "entered" in result[0]["description"]

    def test_exit_event_formatted_correctly(self):
        result = detect([_row("123456789", "Singapore", "port_exit")])
        assert result[0]["anomaly_type"] == "port_exit"
        assert "Singapore" in result[0]["description"]
        assert "exited" in result[0]["description"]

    def test_multiple_events_all_returned(self):
        rows = [
            _row("111111111", "Rotterdam", "port_entry", port_id=1),
            _row("222222222", "Singapore", "port_exit", port_id=2),
        ]
        result = detect(rows)
        assert len(result) == 2

    def test_empty_input_returns_empty(self):
        # Port containment logic lives in PostGIS SQL; no rows = no transitions
        assert detect([]) == []

    def test_metadata_contains_port_info(self):
        result = detect([_row("123456789", "Hamburg", "port_entry", port_id=6)])
        assert result[0]["metadata"]["port_id"] == 6
        assert result[0]["metadata"]["port_name"] == "Hamburg"

    def test_severity_is_low(self):
        result = detect([_row("123456789", "Hamburg", "port_entry")])
        assert result[0]["severity"] == "low"
