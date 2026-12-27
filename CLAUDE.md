# we-the-people

## How the repo is organized

```
collector/            pulls the data into Postgres
  run.py              the commands; only calls each subject's jobs.py
  core/               shared plumbing (database, downloads, settings, backup); no subject code
  health/             data checks and the status report
  federal/            Congress, federal agencies and the President
    members/          people, terms, committees
    votes/            roll calls and each member's vote
    bills/            bills, actions, cosponsors, amendments
    why/              why a bill exists: findings, committee reports, floor statements
    hearings/         committee hearings, witnesses, documents
    floor/            floor schedule, Senate sittings, nominations
    disclosures/      stock trades, annual financial reports, prices
    lobbying/         lobbying reports, the bills they name, lobbyists' donations
    campaigns/        campaign money: totals, PACs, PAC gifts to candidates (FEC)
    districts/        Census facts and map outlines for every House district and state
    rules/            agency rules: proposed and final rules and presidential documents (Federal Register)
  state/              state governments, all 50 states, DC and Puerto Rico
    people/           state legislators and statewide officials
    bills/            state bills, sponsors, actions and votes
    districts/        map outlines for every state senate and house district
  people/             one permanent ID per person across Congress and the states, and every ID other sites use for them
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

New data goes in the subject it describes. A subject with nothing to download (like `people/`) has no `endpoints.py`. A new subject is a new folder under `federal/` or `state/` with those files, added to `TOPICS` in `core/db.py` and to the README table; the layout tests fail until it is. `core` never imports a subject, `federal/` and `state/` never import each other, and `people/` only reads their tables.

## Backfill once, then only what's new

Every source has two parts, decided when it is added:

- the backfill: a command run by hand once (or the first run on an empty database) that loads what already exists;
- the ongoing part: what the nightly run fetches, which is only what is new or changed (by date, change stamp or version), never history already stored.

Once a record is stored, the database is the record. A nightly job that downloads history it already has is a bug. Sources that publish a full current list (who is in office now) are read in full, since that is the only way to see changes.

## Rules

- Python runs in `collector/.venv`, never the system Python. Tests: `.venv/bin/python -m unittest discover -s . -t .` from `collector/`.
- The database is Postgres in Docker (`compose.yaml`, port 5435). Only the database runs in Docker.
- The website reads through the read-only `congress_web` login (`run.py web-login` sets it up); only the collector writes.
- Every member of Congress is keyed by their Bioguide ID, every state official by their Open States ID, and every person by our own permanent ID in `people` (`person_ids` maps each outside ID to it).
- People are linked only by an ID they share (Ballotpedia, Wikipedia, Vote Smart, Wikidata and the like), never by name. IDs that disagree are listed in `person_id_conflicts` for a person to decide, and are never merged automatically, except when a source reissues an ID: the records share an outside ID, only the new one is in office, and name, state, chamber and district all match; `run.py merge-people` merges two IDs, and the old one keeps resolving through `person_merges`.
- Files (downloads, logs, PDFs, backups) live in `~/.we-the-people`, never in the repo.
- The collector runs on the Mac, never in CI. CI only runs tests and format checks.
- No secrets in git. Keys go in `collector/.env`, the database password in the root `.env`.
- This repo is public: commit with the GitHub noreply address, and keep personal details out.
- No comments or docstrings in code, no READMEs besides the root one, and no status notes anywhere in the repo.
