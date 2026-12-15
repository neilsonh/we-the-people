# we-the-people

`README.md` is a short front page linking to `docs/`: `sources.md` (every site we pull from), `collecting.md` (what the collector stores), `running.md` (setup, the job, commands). Keep those current instead of adding other READMEs.

## Rules

- Python runs in `collector/.venv`, never the system Python. The LaunchAgent points at that venv.
- No secrets in git. Keys go in `collector/.env`; `collector/.env.example` lists them.
- Data lives in `~/.we-the-people` (or `$WE_THE_PEOPLE_DATA`), never in the repo.
- The collector runs on the always-on Mac, never in CI. CI only runs tests and format checks, with no network.
- All HTTP goes through `packages/scraper` (via `collector/fetch.py`). URLs live in `collector/endpoints.py`.
- This repo is public: commit with the GitHub noreply address, and keep personal details out of code, docs and commits.
- No comments or docstrings in code. Names and tests explain the code; delete stale comments in any file you touch.
- No status anywhere in the repo: no progress notes, status reports or "as of <date>" lines. Status belongs in chat or the PR description.
