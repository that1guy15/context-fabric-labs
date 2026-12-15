"""Shipping rates for checkout, from the Parcelly API (a fictional vendor)."""

import os

import requests

PARCELLY_URL = os.environ["PARCELLY_URL"]


def quote(weight_grams: int, postcode: str) -> dict:
    r = requests.post(f"{PARCELLY_URL}/v3/quotes", json={"weight_g": weight_grams, "to": postcode}, timeout=10)
    r.raise_for_status()
    return r.json()
