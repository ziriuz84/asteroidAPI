"""Esempi di chiamate HTTP all'API locale (POST + JSON). Avviare prima uvicorn."""

import requests

BASE = "http://127.0.0.1:8000"

r = requests.post(
    f"{BASE}/api/v1/target_list",
    headers={"Content-Type": "application/json"},
    json={
        "latitude": 9,
        "longitude": 44,
        "year": 2023,
        "month": 5,
        "day": 23,
        "hour": 21,
        "minute": 30,
        "max_objects": 50,
        "object_type": "cmt",
    },
    timeout=120,
)
print(r.status_code, r.text)

r = requests.post(
    f"{BASE}/api/v1/neocp_confirmation",
    headers={"Content-Type": "application/json"},
    json={
        "location": {"latitude": 44, "longitude": 9, "altitude": 0},
        "min_score": 0,
        "max_magnitude": 30,
        "height": 0,
    },
    timeout=120,
)
print(r.status_code, r.text)
