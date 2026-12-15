# we-the-people

`README.md` is the only doc: one paragraph on what this is, then a table of every source and what data it gives us. Keep that table current when a source is added or dropped; don't add other docs or READMEs.

## Layout

The collector is one folder per subject. Everything about a subject is in its folder, so a change to it happens in one place:

| Folder | Subject |
| --- | --- |
| `collector/members` | People, terms, contact links, committees and committee seats |
| `collector/votes` | House and Senate roll calls and how each member voted |
| `collector/bills` | Bills, actions, cosponsors, summaries, amendments, links to reports and text |
| `collector/why` | Why a bill exists: findings in the text, committee reports, sponsor floor statements |
| `collector/hearings` | Committee hearings and markups, witnesses, documents |
| `collector/floor` | House floor schedule, Senate sittings, nominations |
| `collector/disclosures` | Stock trades, annual financial reports, prices, scanned paper filings |
| `collector/health` | Data checks and the `status` report, read-only across subjects |
| `collector/core` | Shared plumbing: database, HTTP, settings, job runner, backup. Knows nothing about any subject |

Each subject folder holds the same files:

- `endpoints.py`: every URL the subject requests.
- One module per source or record type, with its parsing and saving (`rollcalls.py`, `billstatus.py`, `meetings.py`).
- `jobs.py`: the functions `run.py` calls. Fetch loops, budgets and fallbacks go here, not in `run.py`.
- `schema.sql`: the subject's tables and indexes. A new column goes in `CREATE TABLE` and also as an `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` line below it.
- `views.sql`: views over those tables. A view that combines subjects lives with the last subject it reads; `members` loads last because its views summarize the others.
- `test_*.py` beside the code they test, plus `samples.py` or `fixtures/` for shared sample data.

Conventions:

- `run.py` only parses the command and calls `<subject>.jobs`. `daily()` is the list of what runs each day.
- A subject may import `core` and another subject's modules. `core` never imports a subject.
- A new source goes in the subject it describes. A new subject is a new folder with the files above, its name added to `TOPICS` in `core/db.py`, and a row in the README table.
- Tables are prefixed by what they hold (`bill_`, `committee_meeting_`, `nomination_`), and anything about a person carries `bioguide_id`.
- Run the tests from `collector/` with `.venv/bin/python -m unittest discover -s . -t .`.

## Rules

- Python runs in `collector/.venv`, never the system Python. The LaunchAgent points at that venv.
- No secrets in git. API keys go in `collector/.env` and the database password in the root `.env`; each has an `.env.example`.
- The database is Postgres in Docker (`compose.yaml`, `127.0.0.1:5435`). Only the database runs in Docker; the collector and web app run on the Mac. Tests use a throwaway schema per connection in `congress_test`.
- Every person is keyed by their Bioguide ID. Other records (bills, votes, committees, organizations) keep their own stable IDs and link to people by Bioguide ID.
- Files (raw downloads, logs, PDFs, nightly `pg_dump` backups) live in `~/.we-the-people` (or `$WE_THE_PEOPLE_DATA`), never in the repo.
- The collector runs on the always-on Mac, never in CI. CI only runs tests and format checks, with no network.
- All HTTP goes through `packages/scraper` (via `collector/core/fetch.py`). URLs live in each subject's `endpoints.py`.
- This repo is public: commit with the GitHub noreply address, and keep personal details out of code, docs and commits.
- No comments or docstrings in code. Names and tests explain the code; delete stale comments in any file you touch.
- No status anywhere in the repo: no progress notes, status reports or "as of <date>" lines. Status belongs in chat or the PR description.
