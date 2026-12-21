# Tech & AI Hiring Tracker

A free, live tracker of open roles at well-known tech and AI companies, read from their **public Greenhouse, Lever, Ashby and SmartRecruiters career boards**. Search, filter by company, ATS platform or remote-only, sort by newest, company or title, and download the snapshot as CSV or JSON.

**Live page:** https://cobaltferntools.github.io/tech-hiring-tracker/

**Raw data (refreshed every 6 hours):**
- JSON: https://cobaltferntools.github.io/tech-hiring-tracker/data.json
- CSV: https://cobaltferntools.github.io/tech-hiring-tracker/data.csv

> Track your own list of Greenhouse, Lever, Ashby & SmartRecruiters companies on a schedule — run [`cobaltfern/ats-job-feed`](https://apify.com/cobaltfern/ats-job-feed) on Apify (pay per job, no API keys needed) or connect via [MCP](https://mcp.apify.com/?tools=cobaltfern/ats-job-feed). Starter templates: [ats-job-feed-starter](https://github.com/cobaltferntools/ats-job-feed-starter).

## Companies tracked

| ATS | Companies |
|---|---|
| Greenhouse | Anthropic, Stripe, Databricks, Figma, Scale AI |
| Ashby | OpenAI, Notion, Ramp, Plaid, Cohere, Linear |
| Lever | Palantir, Zoox, Wealthfront |
| SmartRecruiters | Canva, Wise |

## What the page does

- Summary cards: total open roles, companies tracked, engineering/AI roles, remote roles, roles posted in the last 7 days, and totals per ATS platform.
- Clickable company chips showing each company's total open roles.
- Search across title, company, department and location; filter by company, ATS platform, remote-only and engineering/AI-only; sort by newest, company or title.
- Download the current snapshot as CSV or JSON.

The table lists the newest roles (at least 12 per company, up to 360 total) so every tracked company is represented. The summary counts cover every open role on every tracked board.

## Hiring changes by company and role family

- Every open role is classified into one **role family**: Engineering, AI / ML / Research, Product & Design, Sales / GTM, Operations / Finance / Legal, or Other, using deterministic keyword rules on the job title first, then the department.
- docs/history.json stores per-company and per-role-family open-role counts for every ~6h run, keeping up to 30 days. A re-run within 3 hours replaces the latest snapshot.
- data.json exposes deltas (also mirrored as top-level companyDeltas and roleFamilyBreakdown):
  - companyDeltas: for each company, current open roles, deltaSincePrevRun, delta7d, plus the same per role family.
  - roleFamilyBreakdown: open roles, share, deltaSincePrevRun and delta7d per role family across all companies.
- delta7d compares with the snapshot closest to 7 days earlier (6.5 to 8 days old). Until such a snapshot exists it is null with status "Baseline (tracking)"; it is never estimated. Totals across companies are only compared when the same set of company boards was fetched in both snapshots.
- The page shows both tables, a company × role family matrix, and a role-family filter for the roles list.

## v1.2 additions (2026-12-19)

- **Board status / "No data" guard:** `boardStatus` (in `data.json` and `meta.json`) lists each board as `ok`, `error` (fetch failed) or `suspect_drop` (a previously populated board suddenly returned 0 roles). Boards that are not `ok` are kept in `summary.byCompany` and `companyDeltas` with `openRoles: null`, are shown as "No data" on the page, are not written to that run's `history.json` snapshot, and are excluded from deltas, so an outage never looks like layoffs. If fewer than 8 boards are OK, the run exits with an error and keeps the previous data.
- **Stable IDs:** every job row in `jobs`, `newestRoles` and `data.csv` has `id` = `<companySlug>:<ats>:<nativeId>`, falling back to the first 12 hex characters of the SHA-1 of the posting URL when the board gives no native ID.
- **Deduplication:** within each company board, postings are de-duplicated by the ATS's canonical job ID and by posting URL (first occurrence kept). `summary.duplicatesRemoved` reports how many were removed.
- **New since last visit:** the page stores listed job IDs and the last visit time in the browser's localStorage. The first visit saves a baseline; later visits can filter to postings not listed before.
- **Freshness:** the header shows "Last successful refresh" with its age. An amber banner appears if `updatedAt` is more than 8 hours old or any board status is not `ok`.
- **Flat timestamped CSV:** `docs/data.csv` has `snapshot_utc`, `id` and `role_family` on every row.
- **Methodology & Changelog:** the page has a visible Methodology & Changelog section (v1.0, v1.1, v1.2).

## v1.3 additions (2026-12-20)

- **Per-board pull timestamps:** every entry in `boardStatus` (in `data.json` and `meta.json`) has `fetchedAtUtc`, the exact UTC time that board's fetch finished. The page shows it in the company tooltips and under each company in the "By company" table.
- **Failure policy:** if **all** boards fail, or **more than 50%** of boards are not `ok` (`error` or `suspect_drop`), the script exits with code 1 before writing anything, so `docs/data.json`, `docs/data.csv`, `docs/meta.json` and `docs/history.json` keep the previous snapshot; the workflow fails without committing. If only a few boards fail (up to half), the run is published and those boards keep `openRoles: null` ("No data"), are left out of that run's history and are excluded from deltas, as in v1.2. `data.json` also reports `boardsNotOk`.
- **Shareable filter URLs:** search text, company, role family, ATS, Remote only, Engineering / AI only, "New since last visit" and sort are synced to the URL query string (`history.replaceState`) and restored on load, e.g. `?company=OpenAI&family=Engineering&q=research`. A **Copy filtered link** button copies the current URL.
- **Worked example:** the Methodology section shows how a company × role-family count and its 7-day delta are computed, and why failed boards show "No data" instead of 0.

## v1.4 additions (2026-12-21)

- **Search + location filter:** the live search box matches title, company, department, role family, location and ATS. A new location dropdown groups the displayed roles into Remote, United States, Canada, Europe / UK, APAC, Latin America and Other / unspecified. Both are kept in the URL (`?q=...&loc=...`) and in **Copy filtered link**.
- **Display cap shown:** the counter reads "Showing 360 of N open roles", or "Showing X of 360 displayed (N total)" when filters are active.
- **Remote badge:** spaced and capitalized ("Remote"); not repeated when the location text already contains "Remote".
- **Freshness:** the amber stale-data banner now appears when the data is more than 12 hours old instead of 8, and the expected next refresh time is shown beside "Last successful refresh".
- **7-day change pinned to 00:00 UTC:** the comparison prefers the snapshot closest to 00:00 UTC on the day 7 days earlier (within +/- 3.5 hours), falling back to the closest snapshot 6.5-8 days old. `deltas.weekAgoSelection` reports which rule was used.

## Data sources

Only public, logged-out endpoints are used. No API keys, no accounts, no personal data (recruiter or contact fields are never read).

| ATS | Endpoint |
|---|---|
| Greenhouse | `https://boards-api.greenhouse.io/v1/boards/{slug}/jobs` |
| Lever | `https://api.lever.co/v0/postings/{slug}?mode=json` |
| Ashby | `https://api.ashbyhq.com/posting-api/job-board/{slug}` |
| SmartRecruiters | `https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=N` |

Each role is normalized to: `company`, `ats`, `title`, `department`, `location`, `remote`, `engineeringOrAi`, `postedAt` (UTC), `url`.

## Files

```
scripts/update_jobs.py          Python 3.8+ standard library only; writes docs/data.json, docs/data.csv, docs/meta.json, docs/history.json
docs/index.html                 Static single-page tracker (vanilla HTML/CSS/JS) that reads docs/data.json
docs/data.json, docs/data.csv   Latest snapshot (includes company and role-family deltas)
docs/history.json               Snapshot history of per-company and per-role-family counts (up to 30 days)
docs/meta.json                  Update time, board list, per-ATS totals
.github/workflows/update.yml    Refreshes the data every 6 hours (and on demand) and commits docs/
```

## Run it yourself

```bash
python3 scripts/update_jobs.py
python3 -m http.server -d docs 8000   # then open http://localhost:8000
```

## Deploy on GitHub Pages

1. Push this repository to GitHub.
2. In **Settings → Pages**, set **Source** to *Deploy from a branch*, branch `main`, folder `/docs`.
3. In **Settings → Actions → General → Workflow permissions**, allow *Read and write permissions* so the scheduled workflow can commit updated data.
4. Optionally run the *Update live hiring data* workflow once from the **Actions** tab.

## Disclaimer

Informational only. Job listings belong to the respective companies and link to their official postings. Not affiliated with or endorsed by any listed company or applicant tracking system.

Built by **Cobaltfern Tools** with AI assistance.

## License

MIT License
