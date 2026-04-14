"""Observation utilities: MPC HTTP clients, HTML scrape, NEOCP catalog, astroquery ephemeris.

Uses UTC (:class:`~datetime.UTC`) for "now" when computing ephemeris and alt/az.
Network or parsing failures against MPC or 7timer are raised as
:class:`fastapi.HTTPException` (502 for upstream faults; 400 for invalid stepping).
"""

import datetime
import gettext
import logging
from datetime import UTC

import httpx
import requests
from astroplan import Observer
from fastapi import HTTPException
from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.table import QTable
from astropy.time import Time
from astroquery.mpc import MPC
from bs4 import BeautifulSoup

# from asteroidpy import configuration

_ = gettext.gettext

logger = logging.getLogger(__name__)

# Default read timeout for MPC HTTPS calls (seconds).
REQUEST_TIMEOUT_S = 90

cloudcover_dict = {
    1: "0%-6%",
    2: "6%-19%",
    3: "19%-31%",
    4: "31%-44%",
    5: "44%-56%",
    6: "56%-69%",
    7: "69%-81%",
    8: "81%-94%",
    9: "94%-100%",
}
seeing_dict = {
    1: '<0.5"',
    2: '0.5"-0.75"',
    3: '0.75"-1"',
    4: '1"-1.25"',
    5: '1.25"-1.5"',
    6: '1.5"-2"',
    7: '2"-2.5"',
    8: '>2.5"',
}
transparency_dict = {
    1: "<0.3",
    2: "0.3-0.4",
    3: "0.4-0.5",
    4: "0.5-0.6",
    5: "0.6-0.7",
    6: "0.7-0.85",
    7: "0.85-1",
    8: ">1",
}
liftedIndex_dict = {
    -10: "Below -7",
    -6: "-7 - -5",
    -4: "-5 - -3",
    -1: "-3 - 0",
    2: "0 - 4",
    6: "4 - 8",
    10: "8 - 11",
    15: "Over 11",
}
rh2m_dict = {
    -4: "0%-5%",
    -3: "5%-10%",
    -2: "10%-15%",
    -1: "15%-20%",
    0: "20%-25%",
    1: "25%-30%",
    2: "30%-35%",
    3: "35%-40%",
    4: "40%-45%",
    5: "45%-50%",
    6: "50%-55%",
    7: "55%-60%",
    8: "60%-65%",
    9: "65%-70%",
    10: "70%-75%",
    11: "75%-80%",
    12: "80%-85%",
    13: "85%-90%",
    14: "90%-95%",
    15: "95%-99%",
    16: "100%",
}
wind10m_speed_dict = {
    1: "Below 0.3 m/s",
    2: "0.3-3.4m/s",
    3: "3.4-8.0m/s",
    4: "8.0-10.8m/s",
    5: "10.8-17.2m/s",
    6: "17.2-24.5m/s",
    7: "24.5-32.6m/s",
    8: "Over 32.6m/s",
}


async def httpx_get(url, payload, return_type):
    """Async GET via httpx; returns ``[body, status_code]``.

    Parameters
    ----------
    url : str
        Request URL.
    payload : dict
        Query string parameters.
    return_type : str
        ``"json"`` to decode JSON, anything else returns text.

    Returns
    -------
    list
        ``[parsed_or_text, status_code]``.
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=payload)
    if return_type == "json":
        return [r.json(), r.status_code]
    else:
        return [r.text, r.status_code]


async def httpx_post(url, payload, return_type):
    """Async POST (form body) via httpx; returns ``[body, status_code]``.

    Parameters
    ----------
    url, payload, return_type
        Same semantics as :func:`httpx_get`.

    Returns
    -------
    list
        ``[parsed_or_text, status_code]``.
    """
    async with httpx.AsyncClient() as client:
        r = await client.post(url, data=payload)
    if return_type == "json":
        return [r.json(), r.status_code]
    else:
        return [r.text, r.status_code]


def weather_time(time_init, deltaT):
    """Format a 7timer ``init`` timestamp string plus hour offset as local label.

    Parameters
    ----------
    time_init : str
        Compact datetime ``YYYYMMDDHH`` from the API ``init`` field.
    deltaT : int
        Hours after ``time_init`` (from each ``dataseries`` ``timepoint``).

    Returns
    -------
    str
        Human-readable ``DD/MM HH:MM`` (naive local aggregation as returned by 7timer).
    """
    time_start = datetime.datetime(
        int(time_init[0:4]),
        int(time_init[4:6]),
        int(time_init[6:8]),
        int(time_init[8:10]),
    )
    time = time_start + datetime.timedelta(hours=deltaT)
    return time.strftime("%d/%m %H:%M")


def weather(config):
    """Fetch 7timer astro forecast, assemble an :class:`astropy.table.QTable`, log it.

    ``config`` must expose ``['Observatory']['latitude']`` and ``['longitude']``.

    Raises
    ------
    fastapi.HTTPException
        If the HTTP request fails, the body is not JSON, or ``dataseries`` is invalid.

    Note
    ----
    Not wired to a FastAPI route; intended for scripts or future endpoint use.
    """
    # configuration.load_config(config)
    lat, long = config["Observatory"]["latitude"], config["Observatory"]["longitude"]
    payload = {"lon": long, "lat": lat, "product": "astro", "output": "json"}
    try:
        r = requests.get(
            "https://www.7timer.info/bin/api.pl", params=payload, timeout=30
        )
        r.raise_for_status()
    except requests.RequestException as exc:
        logger.exception("7timer weather request failed")
        raise HTTPException(
            status_code=502, detail="Weather service request failed."
        ) from exc
    try:
        weather_forecast = r.json()
    except ValueError as exc:
        logger.exception("7timer returned non-JSON body")
        raise HTTPException(
            status_code=502, detail="Weather service returned invalid data."
        ) from exc
    table = QTable(
        [[""], [""], [""], [""], [""], [""], [""], [""], [""]],
        names=(
            "Time",
            "Clouds",
            "Seeing",
            "Transp",
            "Instab",
            "Temp",
            "RH",
            "Wind",
            "Precip",
        ),
        meta={"name": "Weather forecast"},
    )
    for time in weather_forecast["dataseries"]:
        table.add_row(
            [
                weather_time(weather_forecast["init"], time["timepoint"]),
                cloudcover_dict[time["cloudcover"]],
                seeing_dict[time["seeing"]],
                transparency_dict[time["transparency"]],
                liftedIndex_dict[time["lifted_index"]],
                str(time["temp2m"]) + " C",
                rh2m_dict[time["rh2m"]],
                time["wind10m"]["direction"]
                + " "
                + wind10m_speed_dict[time["wind10m"]["speed"]],
                time["prec_type"],
            ]
        )
    table.remove_row(0)
    logger.info("Weather forecast:\n%s", table)


def skycoord_format(coord, coordid):
    """Turn MPC table sexagesimal tokens into an :class:`astropy.coordinates.SkyCoord` string.

    Parameters
    ----------
    coord : str
        Space-separated ``H M S`` components from the HTML table.
    coordid : str
        ``"ra"`` for hour-angle style, ``"dec"`` for degrees with sign implied by cells.

    Returns
    -------
    str
        One sexagesimal fragment, e.g. ``12h30m0s`` or ``+15d0m0s``, for :class:`~astropy.coordinates.SkyCoord`.
    """
    temp = coord.split()
    if coordid == "ra":
        return temp[0] + "h" + temp[1] + "m" + temp[2] + "s"
    elif coordid == "dec":
        return temp[0] + "d" + temp[1] + "m" + temp[2] + "s"


def is_visible(config, coord, time):
    """Whether the object is above the horizon at ``time`` (placeholder implementation).

    Expects ``config`` with ``latitude``, ``longitude``, and ``height`` (meters). Used for MPC
    whatsup rows with :class:`~astropy.time.Time`.

    .. note::
       Horizon masking is currently disabled; the function returns ``True`` when parsing succeeds.
       Previously commented code referred to a per-azimuth altitude mask.

    Parameters
    ----------
    config : object
        Observer: ``latitude``, ``longitude``, ``height``.
    coord : SkyCoord or list of str
        Passed-through RA/Dec table cells or a coordinate.
    time : astropy.time.Time
        Observation instant.

    Returns
    -------
    bool
    """
    location = EarthLocation.from_geodetic(
        lat=float(config.latitude) * u.deg,
        lon=float(config.longitude) * u.deg,
        # height=float(config["Observatory"]["altitude"]) * u.m,
        height=float(config.height) * u.m,
    )
    if isinstance(coord, list):
        coord = SkyCoord(
            skycoord_format(coord[0], "ra") + " " + skycoord_format(coord[1], "dec")
        )
    coord = coord.transform_to(AltAz(obstime=time, location=location))
    # configuration.load_config(config)
    result = False
    # if (
    #     coord.az > 315 * u.deg
    #     and coord.az < 45 * u.deg
    #     and coord.alt > float(config["Observatory"]["nord_altitude"]) * u.deg
    # ):
    #     result = True
    # elif (
    #     coord.az > 45 * u.deg
    #     and coord.az < 135 * u.deg
    #     and coord.alt > float(config["Observatory"]["east_altitude"]) * u.deg
    # ):
    #     result = True
    # elif (
    #     coord.az > 135 * u.deg
    #     and coord.az < 225 * u.deg
    #     and coord.alt > float(config["Observatory"]["south_altitude"]) * u.deg
    # ):
    #     result = True
    # elif (
    #     coord.az > 225 * u.deg
    #     and coord.az < 315 * u.deg
    #     and coord.alt > float(config["Observatory"]["west_altitude"]) * u.deg
    # ):
    #     result = True
    result = True
    return result


async def observing_target_list_scraper(url, payload):
    """POST to MPC whatsup, parse the HTML table into rows of stripped cell strings.

    Parameters
    ----------
    url : str
        Full URL to the whatsup endpoint.
    payload : ObjectTargetListPayload | dict
        Form fields; Pydantic models are converted with :meth:`~pydantic.BaseModel.model_dump`.

    Returns
    -------
    list[list[str]]
        Rows of table cells (may include a header row).

    Raises
    ------
    fastapi.HTTPException
        On non-success HTTP status, or if the expected table layout is missing.
    """
    params = payload.model_dump() if hasattr(payload, "model_dump") else payload
    try:
        r = requests.post(url, params=params, timeout=REQUEST_TIMEOUT_S)
        r.raise_for_status()
    except requests.RequestException as exc:
        logger.exception("MPC whatsup HTTP request failed")
        raise HTTPException(
            status_code=502,
            detail="Minor Planet Center (whatsup) request failed.",
        ) from exc
    soup = BeautifulSoup(r.content, "html.parser")
    tables = soup.find_all("table")
    if len(tables) < 4:
        logger.error(
            "MPC whatsup: unexpected HTML (found %s tables, need at least 4)",
            len(tables),
        )
        raise HTTPException(
            status_code=502,
            detail="Unexpected response from Minor Planet Center (whatsup).",
        )
    table = tables[3]
    headerstag = table.find_all("th")
    headers = []
    for header in headerstag:
        headers.append(header.string.strip())
    rowstag = table.find_all("tr")
    datatag = []
    for row in rowstag:
        datatag.append(row.find_all("td"))
    data = []
    for d in datatag:
        temp = []
        for i in d:
            temp.append(i.string.strip())
        data.append(temp)
    return data


async def observing_target_list(payload):
    """Build a list of candidate targets from MPC whatsup for the observer/time window.

    Parameters
    ----------
    payload : ObjectTargetListPayload
        Form parameters including observer lat/lon, datetime, and object class.

    Returns
    -------
    list[dict]
        Each dict has ``designation``, ``magnitude``, ``ra``, ``dec``, ``altitude`` strings.

    Raises
    ------
    fastapi.HTTPException
        Propagated from :func:`observing_target_list_scraper` on transport or HTML errors.
    """
    results = []
    data = await observing_target_list_scraper(
        "https://www.minorplanetcenter.net/whatsup/index", payload
    )
    counter = 0
    for d in data:
        counter += 1
        if counter == 1:
            continue
        if is_visible(
            payload, [d[5], d[6]], Time(d[4].replace("T", " ").replace("z", ""))
        ):
            asteroid = {
                "designation": d[0],
                "magnitude": d[1],
                # "time": d[4].replace("z", ""),
                "ra": skycoord_format(d[5], "ra"),
                "dec": skycoord_format(d[6], "dec"),
                "altitude": d[7],
            }
            results.append(asteroid.copy())
    return results


def neocp_confirmation(payload):
    """Download NEOCP JSON from MPC and add topocentric altitude for the observer at UTC now.

    ``payload.min_score``, ``max_magnitude``, etc. are reserved for future filtering
    (see commented logic in the function body).

    Parameters
    ----------
    payload : NeocpConfirmationPayload
        Observer location and magnitude bounds.

    Returns
    -------
    list[dict]
        One dict per MPC row with keys including ``Temp_Desig``, ``Score``, coordinates, ``Alt.``, etc.

    Raises
    ------
    fastapi.HTTPException
        If the JSON cannot be downloaded or parsed.
    """
    # configuration.load_config(config)
    try:
        r = requests.get(
            "https://www.minorplanetcenter.net/Extended_Files/neocp.json",
            timeout=REQUEST_TIMEOUT_S,
        )
        r.raise_for_status()
    except requests.RequestException as exc:
        logger.exception("NEOCP JSON download failed")
        raise HTTPException(
            status_code=502, detail="Could not download NEOCP data from MPC."
        ) from exc
    try:
        data = r.json()
    except ValueError as exc:
        logger.exception("NEOCP response was not valid JSON")
        raise HTTPException(
            status_code=502, detail="Invalid NEOCP response from MPC."
        ) from exc
    lat = payload.location.latitude
    long = payload.location.longitude
    location = EarthLocation.from_geodetic(lon=float(long), lat=float(lat))
    observing_date = Time(datetime.datetime.now(UTC))
    altaz = AltAz(location=location, obstime=observing_date)
    result = []
    for item in data:
        coord = SkyCoord(float(item["R.A."]) * u.deg, float(item["Decl."]) * u.deg)
        coord_altaz = coord.transform_to(altaz)
        # if int(
        #     item["Score"] > payload.min_score
        #     and is_visible(payload, coord, observing_date)
        #     and float(item["V"] < payload.max_magnitude)
        # ):
        asteroid = {
            "Temp_Desig": item["Temp_Desig"],
            "Score": int(item["Score"]),
            "R.A.": coord.ra.to_string(u.hour),
            "Dec.": coord.dec.to_string(u.degree, alwayssign=True),
            "Alt.": coord_altaz.alt.degree,
            "V": float(item["V"]),
            "N.Obs": int(item["NObs"]),
            "Arc": float(item["Arc"]),
            "Not_Seen_days": float(item["Not_Seen_dys"]),
        }
        # print(asteroid)
        result.append(asteroid)
    return result


def twilight_times(payload):
    """Next astronomical, nautical, and civil twilight times (morning/evening) at the site.

    Uses :class:`astroplan.Observer` with "now" in UTC.

    Parameters
    ----------
    payload : ObserverCoordinates
        Observer latitude (deg), longitude (deg), altitude (m).

    Returns
    -------
    dict[str, str]
        ISO-like strings for ``AstroM``, ``AstroE``, ``CivilM``, ``CivilE``, ``NautiM``, ``NautiE``.
    """
    # configuration.load_config(config)
    location = EarthLocation.from_geodetic(
        float(payload.longitude) * u.deg,
        float(payload.latitude) * u.deg,
        float(payload.altitude) * u.m,
    )
    observer = Observer(name="generic", location=location)
    observing_date = Time(datetime.datetime.now(UTC))
    result = {
        "AstroM": observer.twilight_morning_astronomical(
            observing_date, which="next"
        ).to_value("iso"),
        "AstroE": observer.twilight_evening_astronomical(
            observing_date, which="next"
        ).to_value("iso"),
        "CivilM": observer.twilight_morning_civil(
            observing_date, which="next"
        ).to_value("iso"),
        "CivilE": observer.twilight_evening_civil(
            observing_date, which="next"
        ).to_value("iso"),
        "NautiM": observer.twilight_morning_nautical(
            observing_date, which="next"
        ).to_value("iso"),
        "NautiE": observer.twilight_evening_nautical(
            observing_date, which="next"
        ).to_value("iso"),
    }
    return result


def sun_moon_ephemeris(payload):
    """Sun and Moon rise/set times and Moon illumination at UTC now for the observer.

    Parameters
    ----------
    payload : ObserverCoordinates
        Observer latitude (deg), longitude (deg), altitude (m).

    Returns
    -------
    dict
        ``Sunrise``, ``Sunset``, ``Moonrise``, ``Moonset`` as ISO strings; ``MoonIll`` from astroplan.
    """
    # configuration.load_config(config)
    location = EarthLocation.from_geodetic(
        float(payload.longitude) * u.deg,
        float(payload.latitude) * u.deg,
        float(payload.altitude) * u.m,
    )
    observer = Observer(name="generic", location=location)
    observing_date = Time(datetime.datetime.now(UTC))
    result = {
        "Sunrise": observer.sun_rise_time(observing_date, which="next").to_value("iso"),
        "Sunset": observer.sun_set_time(observing_date, which="next").to_value("iso"),
        "Moonrise": observer.moon_rise_time(observing_date, which="next").to_value(
            "iso"
        ),
        "Moonset": observer.moon_set_time(observing_date, which="next").to_value("iso"),
        "MoonIll": observer.moon_illumination(observing_date),
    }
    return result


def object_ephemeris(payload):
    """MPC ephemeris via :func:`astroquery.mpc.MPC.get_ephemeris`, as list-of-rows.

    Parameters
    ----------
    payload : ObjectEphemerisPayload
        Observer location, target designation, and step (``m``/``h``/``d``/``w``).

    Returns
    -------
    list
        Rows of scalar values (dates formatted ``YYYY-MM-DD HH:MM:SS`` in the table).

    Raises
    ------
    fastapi.HTTPException
        400 if stepping is invalid, 502 if MPC/astroquery fails.
    """
    location = EarthLocation.from_geodetic(
        float(payload.location.longitude) * u.deg,
        float(payload.location.latitude) * u.deg,
        float(payload.location.altitude) * u.m,
    )
    if payload.stepping == "m":
        step = 1 * u.minute
    elif payload.stepping == "h":
        step = "1h"
    elif payload.stepping == "d":
        step = "1d"
    elif payload.stepping == "w":
        step = "7d"
    else:
        logger.warning("%s", _("Wrong stepping code"))
        raise HTTPException(
            status_code=400, detail="Invalid ephemeris stepping interval."
        )
    try:
        eph = MPC.get_ephemeris(
            str(payload.object_name), location=location, step=step, number=30
        )
    except Exception as exc:
        logger.exception("MPC ephemeris query failed for %s", payload.object_name)
        raise HTTPException(
            status_code=502, detail="MPC ephemeris query failed."
        ) from exc
    eph["Date"] = eph["Date"].strftime("%Y-%m-%d %H:%M:%S")
    # eph["Date"] = eph["Date"].to_datetime()
    return eph.as_array().tolist()
