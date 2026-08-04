from unittest.mock import MagicMock

from tests.conftest import POSITION_ROW, REDIS_VESSEL, VESSEL_DETAIL_ROW, VESSEL_ROW


class TestListVessels:
    def test_returns_200_and_list(self, api_client):
        client, conn, redis = api_client
        redis.scan_iter = MagicMock(side_effect=lambda *a, **kw: _async_iter(["vessel:123456789:latest"]))
        redis.mget.return_value = [REDIS_VESSEL]
        response = client.get("/vessels")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_returns_vessel_with_expected_fields(self, api_client):
        client, conn, redis = api_client
        redis.scan_iter = MagicMock(side_effect=lambda *a, **kw: _async_iter(["vessel:123456789:latest"]))
        redis.mget.return_value = [REDIS_VESSEL]
        data = client.get("/vessels").json()
        assert data[0]["mmsi"] == "123456789"
        assert data[0]["lat"] == 51.9
        assert data[0]["lon"] == 4.1

    def test_vessel_type_filter_hits_db(self, api_client):
        client, conn, redis = api_client
        conn.fetch.return_value = [VESSEL_ROW]
        response = client.get("/vessels?vessel_type=70")
        assert response.status_code == 200
        conn.fetch.assert_called_once()

    def test_empty_cache_returns_empty_list(self, api_client):
        client, conn, redis = api_client
        # scan_iter returns nothing by default in fixture
        assert client.get("/vessels").json() == []


class TestVesselArea:
    def test_returns_vessels_within_bounds(self, api_client):
        client, conn, redis = api_client
        conn.fetch.return_value = [VESSEL_ROW]
        response = client.get("/vessels/area?min_lat=51&max_lat=53&min_lon=3&max_lon=5")
        assert response.status_code == 200
        assert response.json()[0]["mmsi"] == "123456789"

    def test_returns_empty_when_no_vessels_in_area(self, api_client):
        client, conn, redis = api_client
        conn.fetch.return_value = []
        response = client.get("/vessels/area?min_lat=0&max_lat=1&min_lon=0&max_lon=1")
        assert response.status_code == 200
        assert response.json() == []

    def test_missing_bbox_params_returns_422(self, api_client):
        client, *_ = api_client
        assert client.get("/vessels/area").status_code == 422


class TestGetVessel:
    def test_known_mmsi_returns_detail(self, api_client):
        client, conn, redis = api_client
        conn.fetchrow.return_value = VESSEL_DETAIL_ROW
        response = client.get("/vessels/123456789")
        assert response.status_code == 200
        data = response.json()
        assert data["mmsi"] == "123456789"
        assert data["length"] == 400.0

    def test_unknown_mmsi_returns_404(self, api_client):
        client, conn, redis = api_client
        conn.fetchrow.return_value = None
        assert client.get("/vessels/999999999").status_code == 404


class TestVesselHistory:
    def test_returns_position_list(self, api_client):
        client, conn, redis = api_client
        conn.fetch.return_value = [POSITION_ROW]
        response = client.get(
            "/vessels/123456789/history"
            "?start=2026-06-17T00:00:00Z&end=2026-06-17T23:59:59Z"
        )
        assert response.status_code == 200
        data = response.json()
        assert data[0]["mmsi"] == "123456789"
        assert data[0]["lat"] == 51.9

    def test_missing_time_range_returns_422(self, api_client):
        client, *_ = api_client
        assert client.get("/vessels/123456789/history").status_code == 422

    def test_empty_range_returns_empty_list(self, api_client):
        client, conn, redis = api_client
        conn.fetch.return_value = []
        response = client.get(
            "/vessels/123456789/history"
            "?start=2026-06-01T00:00:00Z&end=2026-06-01T01:00:00Z"
        )
        assert response.status_code == 200
        assert response.json() == []


class TestHealth:
    def test_health_returns_200(self, api_client):
        client, conn, redis = api_client
        conn.fetchval.return_value = 1
        response = client.get("/health")
        assert response.status_code == 200

    def test_health_shape(self, api_client):
        client, conn, redis = api_client
        conn.fetchval.return_value = 1
        data = client.get("/health").json()
        assert "status" in data
        assert "db" in data
        assert "redis" in data
        assert "uptime_seconds" in data


async def _async_iter(items):
    for item in items:
        yield item
