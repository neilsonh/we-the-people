import json
import re

from federal.districts.census import STATES, district_number

LAYER = re.compile(r"(\d+)(?:st|nd|rd|th) Congressional Districts")


def layers(service_json):
    found = {}
    for layer in json.loads(service_json).get("layers") or []:
        match = LAYER.fullmatch(layer.get("name", "").strip())
        if match:
            found.setdefault(int(match.group(1)), layer["id"])
    return found


def vintage(layer_json):
    description = json.loads(layer_json).get("description") or ""
    return description.split(";")[-1].strip() or None


def districts(geojson, congress):
    page = json.loads(geojson)
    if page.get("error") or page.get("exceededTransferLimit"):
        raise ValueError(f"district outlines for the {congress}th Congress came back incomplete")
    rows = []
    for feature in page.get("features") or []:
        p, geometry = feature.get("properties") or {}, feature.get("geometry")
        number = district_number(p.get(f"CD{congress}") or "")
        state = STATES.get(p.get("STATE"))
        if number is None or state is None or not geometry:
            continue
        rows.append({"state": state, "district": number, "name": p.get("NAME"), "geometry": json.dumps(geometry)})
    return rows
