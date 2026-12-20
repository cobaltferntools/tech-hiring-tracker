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
