"""AsteroidAPI: HTTP endpoints for MPC-oriented observation helpers.

All ``/api/v1/*`` routes expect a JSON body (``POST``) and return
``{"data": ...}`` on success.
"""

from fastapi import FastAPI

from app.libraries.scheduling import (
    neocp_confirmation,
    object_ephemeris,
    observing_target_list,
    sun_moon_ephemeris,
    twilight_times,
)
from app.models import (
    NeocpConfirmationPayload,
    ObjectEphemerisPayload,
    ObjectTargetListPayload,
    ObserverCoordinates,
)

app = FastAPI(
    title="AsteroidAPI",
    version="0.0.1",
    description=(
        "Observation-oriented data from the Minor Planet Center and related "
        "services: target lists, NEOCP summaries, twilight times, Sun/Moon times, "
        "and MPC ephemerides. Use POST with JSON bodies on `/api/v1/*` routes."
    ),
)


@app.get("/")
def root() -> str:
    """Liveness probe; returns a short static string."""
    return "home"


@app.post("/api/v1/target_list")
async def target_list(payload: ObjectTargetListPayload):
    """Scrape the MPC 'What's Observable' page and return visible targets."""
    response = await observing_target_list(payload)
    return {"data": response}


@app.post("/api/v1/neocp_confirmation")
def neocp_confirm_list(payload: NeocpConfirmationPayload):
    """List NEOCP objects from MPC JSON with computed alt/az for the observer."""
    response = neocp_confirmation(payload)
    return {"data": response}


@app.post("/api/v1/twilight")
def get_twilight_times(payload: ObserverCoordinates):
    """Astronomical, nautical, and civil twilight times (next events from now, UTC)."""
    response = twilight_times(payload)
    return {"data": response}


@app.post("/api/v1/sun_moon")
def get_sun_moon_eph(payload: ObserverCoordinates):
    """Sun rise/set, Moon rise/set, and Moon illumination at the observer site."""
    response = sun_moon_ephemeris(payload)
    return {"data": response}


@app.post("/api/v1/object_ephemeris")
def get_object_ephemeris(payload: ObjectEphemerisPayload):
    """MPC ephemeris table via astroquery, formatted as rows of primitive values."""
    response = object_ephemeris(payload)
    return {"data": response}
