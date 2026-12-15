[Home](../README.md) · [Sources](sources.md) · [What we collect](collecting.md) · **Running it**

# Running it

Setup, the scheduled job, commands and checks.

## Rules of the repo

- No secrets in git. Keys live in `collector/.env` (ignored); `collector/.env.example` lists them.
- Collectors run on one always-on Mac, never in CI: residential IP, no time limits, and the sites' terms are aimed at cloud traffic. CI (GitHub Actions) only checks formatting and runs the offline tests.
- `collector/endpoints.py` lists every URL the collector hits; one module per kind of data builds those URLs and parses the replies; `fetch.py` sends every request through `packages/scraper`; `run.py` and `db.py` decide what to fetch and store it.
- Requests look like Chrome on a Mac and are paced like a person (see `packages/scraper` below), one request at a time per site. A 401/403/429 or a bot-check page pauses that site (6 h doubling to 48 h); three errors in a row rest it for 15 min.
- Data lives outside the repo, in `~/.we-the-people/` (set `WE_THE_PEOPLE_DATA` to move it): one SQLite file plus gzipped raw responses so parsing can be redone.
- No comments or docstrings in code, and no status notes anywhere in the repo.

## Setup

Python runs in a project-local `.venv` (built with [uv](https://docs.astral.sh/uv/)), never the system Python.

```
cd collector
uv venv -p python3.13 .venv
uv pip install -p .venv/bin/python -r requirements.txt
.venv/bin/scrapling install        # once per machine: the stealth browser for browser-mode pages
cp .env.example .env               # then fill in the keys you have
.venv/bin/python -m unittest discover -s tests
```

## The scheduled job

`deploy/install-launchd.sh` installs a macOS LaunchAgent from `deploy/launchd/`, filling in this checkout's path and the data folder, and (re)loads it. LaunchAgents only run while the user is logged in, which the Chrome window for eFD needs anyway.

| Job | Schedule | Log |
|---|---|---|
| `we-the-people.daily` | 04:30 and 19:30 | `~/.we-the-people/logs/daily.log` |

```
deploy/install-launchd.sh                                     # install or update
launchctl kickstart gui/$(id -u)/we-the-people.daily          # run now
launchctl bootout gui/$(id -u)/we-the-people.daily            # stop
```

## The collector

`collector/` writes `~/.we-the-people/congress.db` (or `$WE_THE_PEOPLE_DATA/congress.db`):

| Tables | Source |
|---|---|
| `members`, `terms`, `committees`, `committee_members` | `unitedstates/congress-legislators` |
| `roll_calls`, `votes` | `clerk.house.gov` and `senate.gov` roll-call XML |
| `bills`, `bill_actions`, `bill_summaries`, `bill_cosponsors` | GovInfo BILLSTATUS XML; the Congress.gov API (`CONGRESS_API_KEY`) only lists what changed, with GovInfo's bulk listing as the fallback and a Sunday reconcile |
| `stock_prices`, `price_tickers`, `trade_returns` | Yahoo Finance chart data (`prices.py`): daily adjusted closes per ticker and SPY. Each trade's stock and SPY returns from the first trading day on or after the trade date, 30 / 91 / 182 days later, rebuilt every run. Tickers Yahoo doesn't know are marked `unknown` and retried monthly |
| `annual_filings` (`status`, `error`), `annual_assets`, `annual_debts` | House: the Clerk's yearly index and annual report PDFs (`networth.py`), for the last two report years. Senate: eFD's search and report pages (`senate_efd.py`), same years; its `source_url` starts with `https://efdsearch.senate.gov`, and a sub-holding's `account` is the account it sits in. Reports filed on paper are scans, read by a vision model on OpenRouter (`networth_scans.py`): `read_by` names the model, or `checked` when a person went through it. `paper` = not read yet; `review` = the rows or amounts don't check out, or it's a scan a person must compare with the PDF and add to `networth_checked.json` (entry forms below), so it's left out of the views; `partial` = an amendment on paper that changes no totals |
| `ptr_filings` (`chamber`, `status`, `error`), `stock_trades` | House: the Clerk's yearly index and PTR PDFs, read by `packages/house-disclosures`. After changing how reports are read, raise `trades.PARSER`: the next run reads every stored report again, House ones from the saved PDFs (about 20 seconds). Impossible dates are blanked and noted in `error`. `amendments.py` sets `replaced_by` on trades a later filing corrected. Senate: the open-source [matr-co/senate-ptr](https://github.com/matr-co/senate-ptr) dataset (eFD scraped every 2 h, every report since 2023), downloaded once a run and mapped to the same codes as the House. When it is blocked or more than 3 days stale, the trades run lists and reads eFD's trade reports itself (`senate_efd.py`, note key `senate_backup`), starting 3 days before the newest Senate filing it has. Both use eFD's report id, so neither duplicates the other. House reports filed on paper are scans, read by a vision model on OpenRouter (`scans.py`): `read_by` names the model, or `checked` when the rows come from `scan_checked.json`. Rows with an unreadable date, type or amount are held back and counted in `error`. `paper` = not read yet; `review` = handwritten, so compare it with the PDF and add its rows to `scan_checked.json` (an empty list if it only repeats an earlier report). Senate paper filings stay `paper` |

`networth_checked.json` holds one entry per filing a person went through:
- `assets` `[owner, asset, value, account]` and `debts` `[owner, creditor, type, incurred, amount]`: the whole report.
- `base`: start from that filing's rows, leave out assets whose "owner: name" contains a `drop` text, then add the ones given.
- `year`: the year it covers, when the Clerk filed it under another.
- `fix`: the model's reading with these changes, `{"page", "asset", fields to change}` or `"skip": true`; an empty list means the reading is right.
- `partial`: why this amendment changes no totals. `review`: why it can't be used.
A value is the letter of the marked column (`VALUES`, `AMOUNTS`) or a dollar amount from an attached statement. Scans are read in two passes, kept beside the PDF (`~/.we-the-people/raw/annual/<year>/<id>.scan.json`) so a page is paid for once: a small image for orientation and page kind, then only Schedule A and D pages at full size. Income is not read.

Views: `member_scorecard`, `member_vote_stats`, `member_bill_stats`, `current_trades` (every trade once, as last corrected: use this, not `stock_trades`, to count), `member_trade_stats` (both chambers), `trade_scores`, `member_trade_performance`, `annual_net_worth`, `member_net_worth`, `daily_activity`.
- **Net worth**: `net_low` puts every asset at the bottom of its range and every debt at the top, `net_high` the reverse, `net_mid` uses midpoints. Open-ended ranges ("Over $50,000,000") count as their minimum (`open_ended` and `debts_open_ended` say how many), and assets with no stated value count as nothing (`no_value`). `member_net_worth` uses the newest readable filing per year, since amendments restate the whole report (a paper one that only adds or corrects a few assets is saved together with the report it amends). Some members list the whole mortgage on a property they own a share of, which pushes them far too low.
- **Trade score**: points the stock beat the S&P 500 after a buy, or trailed it after a sale (higher = better timing). Measured from the trade date, not the later disclosure date, so it shows the member's timing, not what a copier could get. `member_trade_performance` gives the 3-month average, a dollar-weighted average (bracket midpoints) and the share of trades that beat the market; members with only a few scored trades are noise. Only shares and funds are scored (not options, bonds or stock awards), and not tickers Yahoo no longer has (mostly companies since bought or renamed).
- **Missed-vote %**: roll calls recorded as Not Voting ("Present" isn't missed); quorum calls and Speaker elections left out.
- **With-party %**: Yea/Nay votes where most of the member's party took a side.
- **Bipartisan %**: their bills with at least one cosponsor from another party (withdrawn cosponsors don't count).

Settings live in `collector/.env` (copy `collector/.env.example`) or the environment: `CONGRESS_API_KEY`, `OPENROUTER_API_KEY` for scanned trade and annual reports (optional, paid), and `SENATE_EFD_AGREE=1`, which accepts eFD's agreement page (without it eFD is never contacted). A paused source is skipped until its pause ends; timestamps are stored as UTC `YYYY-MM-DDTHH:MM:SSZ`.

```
cd collector
.venv/bin/python run.py daily                         # what launchd runs: members, votes, trades, scans, prices, net worth, Senate annual reports, net worth scans, bills
.venv/bin/python run.py votes | bills --budget 30000 | trades [--budget N] | scans [--budget PAGES] | prices [--budget N] | networth [--budget N] | networth-scans [--budget PAGES] | senate-efd [--budget PAGES] [--no-trades] | members | status
.venv/bin/python run.py votes --senate-max 1500 --minutes 360   # Senate backlog in one go (default 150 per run)
.venv/bin/python run.py import-votes ~/.we-the-people/raw/senate.gov        # reload archived roll-call XML, no requests
```

senate.gov sits behind Akamai. The collector waits 8 to 14 s between Senate votes and fetches at most 150 per run, so a backlog drains over a few runs instead of one long burst. A 403 pauses senate.gov like any other source, and `source_state.last_error` keeps the start of what the site answered.

eFD answers plain requests with an Akamai bot check, so `senate_efd.py` drives a real Chrome window (profile `senate-efd`): it opens the home page, ticks the agreement box, runs searches as the page's own `fetch` with its CSRF token, and opens each report in the same tab. An Akamai page pauses eFD like a 403. `run.py senate-efd` reads both trade and annual reports by hand.

## packages/scraper

The one fetch layer the collector uses (`collector/fetch.py` wraps it with its pause/archive bookkeeping). Built on [Scrapling](https://github.com/D4Vinci/Scrapling).

- `scraper.request(url, body=None, headers=None, timeout=60, browser=False, wait_idle=False, profile="default")` returns `(status, bytes)`; status 0 is a network error. Sessions and the pacer are per thread, so parallel lanes don't wait on each other.
  - Default: Scrapling's `FetcherSession` on curl_cffi, impersonating Chrome on macOS. TLS handshake, HTTP/2 settings, header order and User-Agent all match a real Chrome. For JSON/XML APIs, PDFs, zips. `body` POSTs JSON (pass a `Content-Type` header for forms).
  - `browser=True`: the machine's own Google Chrome in a visible window, driven by Scrapling's `StealthySession`. Each `profile` is a Chrome profile under `~/Library/Application Support/we-the-people/chrome/`, so cookies carry across pages and across runs. For web pages with bot protection, such as Senate eFD (`senate-efd`). A thread holds one browser; asking for another profile closes the first. Two processes can't open the same profile at once, which the collector's locks already prevent. `request` is GET only; `wait_idle=True` waits for the page's network to go quiet. `browse(url, action)` runs `action(page)` on the open Playwright page and returns its result, for sites that need clicks or in-page requests. `submit_form(url, form_id, field_sets)` opens the page once and posts that form once per set of fields, as the page's own `fetch`, so its cookies and bot-check token go along. About 2-3 s to start, then under a second a page.
- `scraper.wait((lo, hi))` sleeps a human-shaped gap: log-normal around the middle of `(lo, hi)` (never under 60% of `lo`), about 1 in 12 gaps 2-5x longer ("reading the page"), and a 1-4 minute break every 25-60 requests. One pacer per thread.
- Cloudflare: in browser mode, a page that comes back as a Cloudflare challenge is loaded once more with Scrapling's `solve_cloudflare=True` (it waits out "Just a moment..." pages and clicks the Turnstile checkbox). It is not on for every page because it polls ~5 s per page looking for one. Only Cloudflare's own challenges are handled; other CAPTCHAs (reCAPTCHA, hCaptcha, PerimeterX) come back as a challenge page and pause the site.
- `scraper.looks_challenged(text)` spots a bot-check page that is still there (CAPTCHA, PerimeterX, Cloudflare, Akamai); callers pause the site.

```
cd packages/scraper
../../collector/.venv/bin/python -m unittest discover -s tests
```

## packages/house-disclosures

A self-contained Python package (no imports from the rest of the repo) that turns US House financial-disclosure PDFs into structured records. It is pure: give it a PDF (path, bytes or file object), get a `Filing` back. No network, no database; the collector keeps downloading and storing.

- **PTRs** (periodic transaction reports): one `Trade` per row with owner, asset, asset type, ticker, transaction type, trade and notification dates, amount min/max from the official brackets, sub-fields (filing status, description, subholding of, location, comments), source page and warnings. Text is placed into columns by its x position, so nothing leaks between rows or columns.
- **Annual reports**: Schedule A as typed `Holding`s (asset, owner, value range, income types, income range, `Parent ⇒ Child` sub-holdings); every other schedule as rows of column → text.
- **Odd values are kept as filed and flagged**, never silently changed: impossible dates (traded after signing, notified before trading, typed 2015 or 2029), exact dollar figures instead of brackets, text in a date column.
- **Scanned paper filings** come back as `kind="paper"`. `--ocr` (needs `brew install tesseract` and the `[ocr]` extra) gives a preview: header fields and date-bearing lines with per-field confidence, always `needs_review`.

```
cd packages/house-disclosures
uv venv -p /opt/homebrew/bin/python3.13 .venv && uv pip install -p .venv/bin/python -e '.[ocr]'
.venv/bin/house-disclosures parse file.pdf                 # JSON to stdout
.venv/bin/house-disclosures check FOLDER... --json r.json   # invariant checks over every PDF, summary to stdout
.venv/bin/python -m unittest discover -s tests -t .         # unit + golden tests
```

Golden fixtures (`tests/fixtures/golden/`) are hand-checked against the rendered pages; small PDFs are copied into `tests/fixtures/pdfs/`, larger ones are found by DocID in `samples/` or `HOUSE_DISCLOSURES_PDF_DIRS` (skipped if missing). `scripts/` has the dev tools: `fetch_samples.py` (polite sample downloader into the git-ignored `samples/`), `compare_db.py` (read-only diff against the collector's `congress.db`), `crosscheck.py` (re-reads every value with PDFium), `make_golden.py`, `dump.py`, `render.py`.

## web

A Next.js app that reads `congress.db` straight from the data folder, read-only, with Node's built-in SQLite. Local only for now.

```
cd web
npm install
npm run dev        # http://localhost:3000
npm test && npm run lint && npx tsc --noEmit
```
