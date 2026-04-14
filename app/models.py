"""Pydantic payloads for JSON bodies on POST ``/api/v1/*`` endpoints.

Field names mirror the forms expected by the Minor Planet Center where applicable.
"""

from enum import Enum

from pydantic import BaseModel, Field


class ObjectType(str, Enum):
    """MPC what's up form value for object class."""

    asteroid = "mp"
    comet = "cmt"
    nea = "neo"


class Stepping(str, Enum):
    """Ephemeris step size sent to MPC (maps to astroquery step argument)."""

    m = "m"
    h = "h"
    d = "d"
    w = "w"


class ObserverCoordinates(BaseModel):
    """Geodetic observer position (degrees above WGS84 ellipsoid; altitude in meters)."""

    latitude: float
    longitude: float
    altitude: float = 0


class NeocpConfirmationPayload(BaseModel):
    """Inputs for filtering/listing NEOCP candidates (some filters are reserved for future use)."""

    location: ObserverCoordinates
    min_score: int = 0
    max_magnitude: int
    height: int = 0


class ObjectTargetListPayload(BaseModel):
    """Parameters for the MPC 'What's Observable' web form (whatsup)."""

    utf8: str = "%E2%9C%93"
    authenticity_token: str = Field(
        default="W5eBzzw9Clj4tJVzkz0z%2F2EK18jvSS%2BffHxZpAshylg%3D",
        description="CSRF token from the MPC site; update if the form rejects requests.",
    )
    latitude: float
    longitude: float
    height: float = 0
    year: int
    month: int
    day: int
    hour: int
    minute: int
    duration: int = 1
    max_objects: int = 10
    min_alt: int = 0
    solar_elong: int = 0
    lunar_elong: int = 0
    object_type: ObjectType
    submit: str = "Submit"


class ObjectEphemerisPayload(BaseModel):
    """MPC ephemeris query: designation or packed ID plus site coordinates."""

    location: ObserverCoordinates
    object_name: str
    stepping: Stepping
