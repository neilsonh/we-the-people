# we-the-people

## How the repo is organized

```
collector/            pulls the data into Postgres
  run.py              the commands; only calls each subject's jobs.py
  core/               shared plumbing (database, downloads, settings, backup); no subject code
  health/             data checks and the status report
  members/            people, terms, committees
  votes/              roll calls and each member's vote
  bills/              bills, actions, cosponsors, amendments
  why/                why a bill exists: findings, committee reports, floor statements
  hearings/           committee hearings, witnesses, documents
  floor/              floor schedule, Senate sittings, nominations
  disclosures/        stock trades, annual financial reports, prices
  lobbying/           lobbying reports, the bills they name, lobbyists' donations
  campaigns/          campaign money: totals, PACs, PAC gifts to candidates (FEC)
  districts/          Census facts and map outlines for every House district and state
  states/             state legislators and statewide officials, all 50 states, DC and Puerto Rico
packages/scraper/     the only code that makes web requests
packages/house-disclosures/  reads House disclosure PDFs
web/                  the website, reads Postgres
deploy/               the LaunchAgent that runs the collector
README.md             what this is, and a table of every source
```

Every subject folder has the same files:

- `endpoints.py`: every web address the subject uses
- one file per source, which reads it and saves it
- `jobs.py`: what `run.py` runs for the subject
- `schema.sql`: its tables (new columns also get an `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` line)
- `views.sql`: its summary views
- `test_*.py`: its tests, beside the code

New data goes in the subject it describes. A new subject is a new folder with those files, added to `TOPICS` in `core/db.py` and to the README table. `core` never imports a subject.

## Rules

- Python runs in `collector/.venv`, never the system Python. Tests: `.venv/bin/python -m unittest discover -s . -t .` from `collector/`.
- The database is Postgres in Docker (`compose.yaml`, port 5435). Only the database runs in Docker.
- The website reads through the read-only `congress_web` login (`run.py web-login` sets it up); only the collector writes.
- Every person is keyed by their Bioguide ID.
- Files (downloads, logs, PDFs, backups) live in `~/.we-the-people`, never in the repo.
- The collector runs on the Mac, never in CI. CI only runs tests and format checks.
- No secrets in git. Keys go in `collector/.env`, the database password in the root `.env`.
- This repo is public: commit with the GitHub noreply address, and keep personal details out.
- No comments or docstrings in code, no READMEs besides the root one, and no status notes anywhere in the repo.
