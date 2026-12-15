[Home](../README.md) · **Sources** · [What we collect](collecting.md) · [Running it](running.md)

# Where the data comes from

Every site the collector pulls from and the script that pulls it. The scripts are split by kind of data (`votes.py` reads both House and Senate votes). `collector/endpoints.py` lists the exact URLs.

| Source | What we pull | Scripts |
|---|---|---|
| [congress-legislators](https://github.com/unitedstates/congress-legislators) | Members, terms, committees and their seats, member photos | `members.py` |
| [House Clerk roll calls](https://clerk.house.gov/Votes) | Every House roll call and each member's vote | `votes.py` |
| [Senate roll calls](https://www.senate.gov/legislative/votes_new.htm) | Every Senate roll call and each senator's vote | `votes.py` |
| [GovInfo bill status](https://www.govinfo.gov/bulkdata/BILLSTATUS) | Every bill, its actions, cosponsors and official summaries | `bills.py` |
| [Congress.gov API](https://api.congress.gov) | Which bills changed since the last run (free key in `.env`) | `congress_api.py` |
| [House financial disclosures](https://disclosures-clerk.house.gov/FinancialDisclosure) | House stock trade reports (PTR PDFs), electronic and scanned paper | `trades.py`, `scans.py` |
| [House annual disclosures](https://disclosures-clerk.house.gov/FinancialDisclosure) | What each House member owns and owes, electronic and scanned paper | `networth.py`, `networth_scans.py`, [`packages/house-disclosures`](../packages/house-disclosures) |
| [OpenRouter](https://openrouter.ai) (paid key) | A vision model that reads the scanned House reports | `scans.py`, `networth_scans.py` |
| [senate-ptr](https://github.com/matr-co/senate-ptr) | Senate stock trade reports, one JSON download a day. The main source for Senate trades | `senate_trades.py` |
| [Senate eFD](https://efdsearch.senate.gov/search/) (in Chrome, profile `senate-efd`) | Senators' annual reports (what each owns and owes). Also the backup for Senate trades: when senate-ptr is blocked or more than 3 days stale, the trades run reads the trade reports here instead | `senate_efd.py` |
| [Yahoo Finance](https://finance.yahoo.com) price charts | Daily adjusted closes for every traded ticker plus SPY | `prices.py` |

eFD has an Akamai bot check and an agreement page (no commercial use, credit ratings or fundraising). It opens in real Chrome, which passes the check, and ticks the agreement because `SENATE_EFD_AGREE=1` is set. Senate reports filed on paper are scans and are not read.

Member photos come from the public-domain [unitedstates/images](https://github.com/unitedstates/images) set; the web page loads them from there.
