import pytest
from src.ingestion.parser import parse_message, AISValidationError, PositionRecord, VesselInfo
from tests.fixtures.ais_messages import (
    VALID_POSITION_REPORT,
    VALID_POSITION_REPORT_MAX_SPEED,
    POSITION_REPORT_SPEED_UNAVAILABLE,
    VALID_SHIP_STATIC,
    INVALID_MMSI_SHORT,
    INVALID_LAT_OUT_OF_RANGE,
    INVALID_LON_OUT_OF_RANGE,
    POSITION_MISSING_OPTIONAL_FIELDS,
)


class TestPositionReportParsing:
    def test_valid_position_report_returns_position_record(self):
        result = parse_message(VALID_POSITION_REPORT)
        assert isinstance(result, PositionRecord)
        assert result.mmsi == "123456789"
        assert result.lat == pytest.approx(48.8566)
        assert result.lon == pytest.approx(2.3522)
        assert result.speed == pytest.approx(12.5)
        assert result.heading == 180

    def test_valid_position_at_max_allowed_speed(self):
        result = parse_message(VALID_POSITION_REPORT_MAX_SPEED)
        assert isinstance(result, PositionRecord)
        assert result.speed == pytest.approx(102.2)

    def test_speed_102_3_normalized_to_none(self):
        result = parse_message(POSITION_REPORT_SPEED_UNAVAILABLE)
        assert isinstance(result, PositionRecord)
        assert result.speed is None

    def test_heading_511_normalized_to_none(self):
        result = parse_message(POSITION_REPORT_SPEED_UNAVAILABLE)
        assert isinstance(result, PositionRecord)
        assert result.heading is None

    def test_missing_optional_fields_handled_gracefully(self):
        result = parse_message(POSITION_MISSING_OPTIONAL_FIELDS)
        assert isinstance(result, PositionRecord)
        assert result.speed is None
        assert result.heading is None
        assert result.course is None
        assert result.status is None


class TestShipStaticDataParsing:
    def test_valid_ship_static_returns_vessel_info(self):
        result = parse_message(VALID_SHIP_STATIC)
        assert isinstance(result, VesselInfo)
        assert result.mmsi == "123456789"
        assert result.name == "EVER GIVEN"
        assert result.vessel_type == 70
        assert result.callsign == "VRPX6"

    def test_vessel_dimensions_parsed(self):
        result = parse_message(VALID_SHIP_STATIC)
        assert isinstance(result, VesselInfo)
        assert result.length == 300.0
        assert result.width == 50.0


class TestValidation:
    def test_invalid_mmsi_too_short_raises(self):
        with pytest.raises(AISValidationError, match="MMSI"):
            parse_message(INVALID_MMSI_SHORT)

    def test_lat_above_90_raises(self):
        with pytest.raises(AISValidationError, match="lat"):
            parse_message(INVALID_LAT_OUT_OF_RANGE)

    def test_lon_above_180_raises(self):
        with pytest.raises(AISValidationError, match="lon"):
            parse_message(INVALID_LON_OUT_OF_RANGE)

    def test_unknown_message_type_returns_none(self):
        msg = {"MessageType": "StandardSearchAndRescueAircraftReport", "MetaData": {}, "Message": {}}
        result = parse_message(msg)
        assert result is None
