import json
import re

FIPS = {
    "01": "AL",
    "02": "AK",
    "04": "AZ",
    "05": "AR",
    "06": "CA",
    "08": "CO",
    "09": "CT",
    "10": "DE",
    "11": "DC",
    "12": "FL",
    "13": "GA",
    "15": "HI",
    "16": "ID",
    "17": "IL",
    "18": "IN",
    "19": "IA",
    "20": "KS",
    "21": "KY",
    "22": "LA",
    "23": "ME",
    "24": "MD",
    "25": "MA",
    "26": "MI",
    "27": "MN",
    "28": "MS",
    "29": "MO",
    "30": "MT",
    "31": "NE",
    "32": "NV",
    "33": "NH",
    "34": "NJ",
    "35": "NM",
    "36": "NY",
    "37": "NC",
    "38": "ND",
    "39": "OH",
    "40": "OK",
    "41": "OR",
    "42": "PA",
    "44": "RI",
    "45": "SC",
    "46": "SD",
    "47": "TN",
    "48": "TX",
    "49": "UT",
    "50": "VT",
    "51": "VA",
    "53": "WA",
    "54": "WV",
    "55": "WI",
    "56": "WY",
    "72": "PR",
}
CHAMBERS = {"upper": "SLDU", "lower": "SLDL"}
LAYER = re.compile(r"(\d{4}) State Legislative Districts - (Upper|Lower)")
UNDEFINED = "not defined"


def layers(service_json):
    found = {}
    for layer in json.loads(service_json).get("layers") or []:
        match = LAYER.fullmatch(layer.get("name", "").strip())
        if match:
            found.setdefault((int(match.group(1)), match.group(2).lower()), layer["id"])
    if not found:
        return {}
    newest = max(year for year, _ in found)
    return {chamber: layer for (year, chamber), layer in found.items() if year == newest}


def vintage(layer_json):
    description = json.loads(layer_json).get("description") or ""
    return description.split(";")[-1].strip() or None


def districts(geojson, chamber):
    page = json.loads(geojson)
    if page.get("error") or page.get("exceededTransferLimit"):
        raise ValueError(f"{chamber} chamber district outlines came back incomplete")
    rows = []
    for feature in page.get("features") or []:
        p, geometry = feature.get("properties") or {}, feature.get("geometry")
        state, code, name = FIPS.get(p.get("STATE")), p.get(CHAMBERS[chamber]), (p.get("NAME") or "").strip()
        if not state or not code or not name or not geometry or UNDEFINED in name.lower():
            continue
        rows.append(
            {
                "state": state,
                "chamber": chamber,
                "code": code,
                "name": name,
                "short_name": (p.get("BASENAME") or name).strip(),
                "geometry": json.dumps(geometry),
            }
        )
    return rows


def key(text):
    words = re.sub(r"[^a-z0-9]+", " ", text.lower().replace("&", " and ")).split()
    return "".join(str(int(w)) if w.isdigit() else w for w in words if w != "and")


def seat_keys(short_name, name):
    return {key(short_name), key(name)} - {""}


def link(people, shapes):
    by_key = {}
    for s in shapes:
        for k in seat_keys(s["short_name"], s["name"]):
            by_key.setdefault((s["state"], s["chamber"], k), set()).add(s["code"])
    rows = []
    for p in people:
        chamber = "upper" if p["chamber"] == "legislature" else p["chamber"]
        mine = key(p["district"] or "")
        found = by_key.get((p["state"], chamber, mine)) or (
            by_key.get((p["state"], chamber, mine[:-1])) if re.fullmatch(r"\d+[a-z]", mine) else None
        )
        if found and len(found) == 1:
            rows.append({"person_id": p["id"], "state": p["state"], "chamber": chamber, "code": next(iter(found))})
    return rows
