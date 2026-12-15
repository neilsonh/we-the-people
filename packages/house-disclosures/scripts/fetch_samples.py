import argparse
import random
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BASE = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs"
PTR_BASE = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs"
USER_AGENT = "house-disclosures-test-fetcher/0.1 (personal research; one request every 3-6 s)"
STOP_CODES = {401, 403, 429}
ROOT = Path(__file__).resolve().parent.parent / "samples"


class Stop(Exception):
    pass


def get(url):
    time.sleep(random.uniform(3, 6))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"fetch failed {url}: {e}", flush=True)
        return 0, b""


def index(year):
    path = ROOT / "index" / f"{year}FD.zip"
    if not path.exists():
        status, data = get(f"{BASE}/{year}FD.zip")
        if status in STOP_CODES:
            raise Stop(f"HTTP {status} on index {year}")
        if status != 200:
            print(f"index {year}: HTTP {status}, skipping", flush=True)
            return []
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    with zipfile.ZipFile(path) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".xml"))
        root = ET.fromstring(zf.read(name).decode("utf-8-sig"))
    return [
        {k: (m.findtext(k) or "").strip() for k in ("DocID", "FilingType", "Last", "First", "StateDst", "FilingDate")}
        for m in root.iter("Member")
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, nargs="+", default=[2022, 2023, 2024, 2025])
    ap.add_argument("--per-year", type=int, default=80)
    ap.add_argument("--paper-per-year", type=int, default=3)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument(
        "--paper-ptr-years",
        type=int,
        nargs="*",
        default=[],
        help="also fetch every scanned paper PTR listed for these years",
    )
    args = ap.parse_args()
    rng = random.Random(args.seed)
    plan = []
    for year in args.years:
        rows = [r for r in index(year) if r["FilingType"] == "O"]
        efiled = [r for r in rows if r["DocID"].startswith("1")]
        paper = [r for r in rows if not r["DocID"].startswith("1")]
        rng.shuffle(efiled)
        rng.shuffle(paper)
        pick = efiled[: args.per_year] + paper[: args.paper_per_year]
        print(f"{year}: {len(rows)} annual filings ({len(efiled)} e-filed), sampling {len(pick)}", flush=True)
        plan += [(year, r["DocID"]) for r in pick]
    for year in args.paper_ptr_years:
        rows = [r for r in index(year) if r["FilingType"] == "P" and not r["DocID"].startswith("2")]
        print(f"{year}: {len(rows)} paper PTRs", flush=True)
        plan += [(year, "ptr:" + r["DocID"]) for r in rows]
    done = 0
    for year, doc in plan:
        if doc.startswith("ptr:"):
            doc = doc[4:]
            out = ROOT / "paper_ptr" / str(year) / f"{doc}.pdf"
            url = f"{PTR_BASE}/{year}/{doc}.pdf"
        else:
            out = ROOT / "annual" / str(year) / f"{doc}.pdf"
            url = f"{BASE}/{year}/{doc}.pdf"
        if out.exists():
            continue
        status, data = get(url)
        if status in STOP_CODES:
            raise Stop(f"HTTP {status} on {year}/{doc}")
        if status != 200 or not data.startswith(b"%PDF"):
            print(f"skip {year}/{doc}: HTTP {status}", flush=True)
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        done += 1
        if done % 20 == 0:
            print(f"downloaded {done}", flush=True)
    print(f"finished: {done} new files", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        print(f"STOPPED: {e}", flush=True)
        sys.exit(2)
