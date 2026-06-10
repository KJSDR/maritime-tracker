VALID_POSITION_REPORT = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "123456789", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 123456789,
            "Latitude": 48.8566,
            "Longitude": 2.3522,
            "Sog": 12.5,
            "TrueHeading": 180,
            "Cog": 182.0,
            "NavigationalStatus": 0,
        }
    },
}

VALID_POSITION_REPORT_MAX_SPEED = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "987654321", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 987654321,
            "Latitude": -33.8688,
            "Longitude": 151.2093,
            "Sog": 102.2,
            "TrueHeading": 90,
            "Cog": 90.0,
            "NavigationalStatus": 0,
        }
    },
}

POSITION_REPORT_SPEED_UNAVAILABLE = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "111222333", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 111222333,
            "Latitude": 51.5074,
            "Longitude": -0.1278,
            "Sog": 102.3,
            "TrueHeading": 511,
            "Cog": 360.0,
            "NavigationalStatus": 15,
        }
    },
}

VALID_SHIP_STATIC = {
    "MessageType": "ShipStaticData",
    "MetaData": {"MMSI": "123456789", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "ShipStaticData": {
            "UserID": 123456789,
            "Name": "EVER GIVEN",
            "Type": 70,
            "ImoNumber": 9811000,
            "CallSign": "VRPX6",
            "Dimension": {"A": 200, "B": 100, "C": 20, "D": 30},
            "CountryCode": "HKG",
        }
    },
}

INVALID_MMSI_SHORT = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "12345", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 12345,
            "Latitude": 48.8566,
            "Longitude": 2.3522,
            "Sog": 5.0,
            "TrueHeading": 90,
            "Cog": 90.0,
            "NavigationalStatus": 0,
        }
    },
}

INVALID_LAT_OUT_OF_RANGE = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "123456789", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 123456789,
            "Latitude": 91.0,
            "Longitude": 2.3522,
            "Sog": 5.0,
            "TrueHeading": 90,
            "Cog": 90.0,
            "NavigationalStatus": 0,
        }
    },
}

INVALID_LON_OUT_OF_RANGE = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "123456789", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 123456789,
            "Latitude": 48.8566,
            "Longitude": 181.0,
            "Sog": 5.0,
            "TrueHeading": 90,
            "Cog": 90.0,
            "NavigationalStatus": 0,
        }
    },
}

POSITION_MISSING_OPTIONAL_FIELDS = {
    "MessageType": "PositionReport",
    "MetaData": {"MMSI": "123456789", "time_utc": "2026-06-10T12:00:00Z"},
    "Message": {
        "PositionReport": {
            "UserID": 123456789,
            "Latitude": 48.8566,
            "Longitude": 2.3522,
        }
    },
}
