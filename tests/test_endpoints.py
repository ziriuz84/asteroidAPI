from unittest.mock import AsyncMock, patch

TARGET_LIST_BODY = {
    "latitude": 9.0,
    "longitude": 44.0,
    "year": 2023,
    "month": 5,
    "day": 23,
    "hour": 21,
    "minute": 30,
    "max_objects": 50,
    "object_type": "cmt",
}

NEOCP_BODY = {
    "location": {"latitude": 44.0, "longitude": 9.0, "altitude": 0.0},
    "min_score": 0,
    "max_magnitude": 30,
    "height": 0,
}

OBSERVER_BODY = {
    "latitude": 45.0,
    "longitude": 9.0,
    "altitude": 300.0,
}

EPHEMERIS_BODY = {
    "location": {"latitude": 45.0, "longitude": 9.0, "altitude": 300.0},
    "object_name": "1",
    "stepping": "h",
}


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json() == "home"


@patch(
    "app.main.observing_target_list",
    new_callable=AsyncMock,
)
def test_target_list_post(mock_targets, client):
    mock_targets.return_value = [
        {
            "designation": "(12345)",
            "magnitude": "18.5",
            "ra": "10h20m30s",
            "dec": "+05d30m00s",
            "altitude": "45.0",
        }
    ]
    r = client.post("/api/v1/target_list", json=TARGET_LIST_BODY)
    assert r.status_code == 200
    payload = r.json()
    assert "data" in payload
    assert len(payload["data"]) == 1
    assert payload["data"][0]["designation"] == "(12345)"


def test_target_list_post_rejects_get(client):
    r = client.get("/api/v1/target_list", params=TARGET_LIST_BODY)
    assert r.status_code == 405


@patch("app.main.neocp_confirmation")
def test_neocp_confirmation_post(mock_neocp, client):
    mock_neocp.return_value = [
        {
            "Temp_Desig": "TEST01",
            "Score": 100,
            "R.A.": "12h 0m 0s",
            "Dec.": "+0d 0m 0s",
            "Alt.": 45.0,
            "V": 18.0,
            "N.Obs": 5,
            "Arc": 2.5,
            "Not_Seen_days": 0.5,
        }
    ]
    r = client.post("/api/v1/neocp_confirmation", json=NEOCP_BODY)
    assert r.status_code == 200
    assert r.json()["data"][0]["Temp_Desig"] == "TEST01"


@patch("app.main.twilight_times")
def test_twilight_post(mock_tw, client):
    mock_tw.return_value = {"AstroM": "2020-01-01T12:00:00"}
    r = client.post("/api/v1/twilight", json=OBSERVER_BODY)
    assert r.status_code == 200
    assert r.json()["data"]["AstroM"] == "2020-01-01T12:00:00"


@patch("app.main.sun_moon_ephemeris")
def test_sun_moon_post(mock_sm, client):
    mock_sm.return_value = {"Sunrise": "2020-01-01T07:00:00"}
    r = client.post("/api/v1/sun_moon", json=OBSERVER_BODY)
    assert r.status_code == 200
    assert r.json()["data"]["Sunrise"] == "2020-01-01T07:00:00"


@patch("app.main.object_ephemeris")
def test_object_ephemeris_post(mock_eph, client):
    mock_eph.return_value = [[1.0, 2.0, 3.0]]
    r = client.post("/api/v1/object_ephemeris", json=EPHEMERIS_BODY)
    assert r.status_code == 200
    assert r.json()["data"] == [[1.0, 2.0, 3.0]]


def test_object_ephemeris_validation_error(client):
    r = client.post("/api/v1/object_ephemeris", json={"object_name": "x"})
    assert r.status_code == 422
