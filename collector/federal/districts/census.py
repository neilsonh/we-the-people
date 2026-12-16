import json
import re

STATES = {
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
    "60": "AS",
    "66": "GU",
    "69": "MP",
    "72": "PR",
    "78": "VI",
}
FACT = re.compile(r"DP0\d_\d{4}P?E")
MISSING = -555555555
BATCH = 49


def facts(variables_json):
    found = json.loads(variables_json)["variables"]
    return {
        name: {"label": v.get("label"), "concept": v.get("concept")}
        for name, v in sorted(found.items())
        if FACT.fullmatch(name)
    }


def batches(names):
    names = sorted(names)
    return [names[i : i + BATCH] for i in range(0, len(names), BATCH)]


def number(raw):
    if raw in (None, ""):
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    if value <= MISSING:
        return None
    return int(value) if value.is_integer() else value


def district_number(code):
    if code in ("00", "98"):
        return 0
    return int(code) if code.isdigit() else None


def merge(profiles, geo_type, text):
    header, *rows = json.loads(text)
    for row in rows:
        r = dict(zip(header, row))
        state = STATES.get(r["state"])
        district = district_number(r["congressional district"]) if geo_type == "district" else 0
        if state is None or district is None:
            continue
        entry = profiles.setdefault((geo_type, state, district), {"name": r.get("NAME"), "facts": {}})
        entry["facts"].update({k: number(v) for k, v in r.items() if FACT.fullmatch(k)})
    return profiles
