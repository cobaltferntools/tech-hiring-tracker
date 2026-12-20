#!/usr/bin/env python3
"""Tech & AI Hiring Tracker data builder (Cobaltfern Tools).

Python 3.8+ standard library only. Fetches open roles from public, logged-out
career-board JSON endpoints (Greenhouse, Lever, Ashby, SmartRecruiters) and
writes docs/data.json, docs/data.csv, docs/meta.json and docs/history.json.

Also classifies every open role into a role family and records per-company and
per-role-family counts in docs/history.json (up to 30 days) to compute run-over-run
and week-over-week hiring deltas.

Usage: python3 scripts/update_jobs.py
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
UA = "Mozilla/5.0 (compatible; CobaltfernHiringTracker/1.0; +https://github.com/cobaltferntools)"
TIMEOUT = 40
MAX_ROWS = 360          # roles written to data.json / data.csv
PER_COMPANY_MIN = 12    # guarantee each company is represented before filling by recency

# (display name, ats, board slug) - every board verified live (HTTP 200 with open roles) on 2026-12-19.
COMPANIES = [
    ("Anthropic", "greenhouse", "anthropic"),
    ("Stripe", "greenhouse", "stripe"),
    ("Databricks", "greenhouse", "databricks"),
    ("Figma", "greenhouse", "figma"),
    ("Scale AI", "greenhouse", "scaleai"),
    ("OpenAI", "ashby", "openai"),
    ("Notion", "ashby", "notion"),
    ("Ramp", "ashby", "ramp"),
    ("Plaid", "ashby", "plaid"),
    ("Cohere", "ashby", "cohere"),
    ("Linear", "ashby", "linear"),
    ("Palantir", "lever", "palantir"),
    ("Zoox", "lever", "zoox"),
    ("Wealthfront", "lever", "wealthfront"),
    ("Canva", "smartrecruiters", "Canva"),
    ("Wise", "smartrecruiters", "wise"),
]

ENG_AI_RE = re.compile(
    r"\b(engineer|engineering|developer|software|swe|sre|devops|infrastructure|platform|"
    r"machine learning|ml|ai|artificial intelligence|llm|research scientist|researcher|"
    r"research engineer|data scien\w*|applied scien\w*|security engineer|architect|"
    r"backend|back-end|frontend|front-end|full[- ]?stack|mobile|ios|android|firmware|"
    r"embedded|hardware|robotics|inference|training|evals?|model)\b",
    re.I,
)


def get_json(url, retries=3):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code in (404, 400):
                return e.code, None
        except Exception as e:  # network / timeout / decode
            last = str(e)[:120]
        time.sleep(1.5 * (attempt + 1))
    return last, None


def to_iso(v):
    """Return a UTC ISO-8601 string (seconds precision) or None."""
    if v is None or v == "":
        return None
    try:
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            n = float(v)
            if n > 1e11:  # milliseconds
                n /= 1000.0
            d = dt.datetime.fromtimestamp(n, dt.timezone.utc)
        else:
            s = str(v).strip().replace("Z", "+00:00")
            d = dt.datetime.fromisoformat(s)
            if d.tzinfo is None:
                d = d.replace(tzinfo=dt.timezone.utc)
            d = d.astimezone(dt.timezone.utc)
        return d.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def clean(s):
    if s is None:
        return None
    s = re.sub(r"\s+", " ", str(s)).strip()
    s = re.sub(r",\s*,", ",", s)  # "Paris, , France" -> "Paris, France"
    return s or None


def is_remote_text(*vals):
    return any(re.search(r"\bremote\b", str(v or ""), re.I) for v in vals)


# ---------------------------------------------------------------- fetchers
def fetch_greenhouse(slug):
    url = "https://boards-api.greenhouse.io/v1/boards/%s/jobs" % urllib.parse.quote(slug)
    st, d = get_json(url)
    if st != 200 or not isinstance(d, dict):
        return st, []
    out = []
    for j in d.get("jobs") or []:
        loc = clean((j.get("location") or {}).get("name"))
        depts = [x.get("name") for x in (j.get("departments") or []) if isinstance(x, dict) and x.get("name")]
        out.append({
            "title": clean(j.get("title")),
            "department": clean(depts[0]) if depts else None,
            "location": loc,
            "remote": is_remote_text(loc, j.get("title")),
            "postedAt": to_iso(j.get("first_published") or j.get("updated_at")),
            "url": j.get("absolute_url"),
        })
    return st, out


def fetch_lever(slug):
    url = "https://api.lever.co/v0/postings/%s?mode=json" % urllib.parse.quote(slug)
    st, d = get_json(url)
    if st != 200 or not isinstance(d, list):
        return st, []
    out = []
    for j in d:
        c = j.get("categories") or {}
        loc = clean(c.get("location"))
        wt = str(j.get("workplaceType") or "").lower()
        out.append({
            "title": clean(j.get("text")),
            "department": clean(c.get("department") or c.get("team")),
            "location": loc,
            "remote": wt == "remote" or is_remote_text(loc, " ".join(c.get("allLocations") or [])),
            "postedAt": to_iso(j.get("createdAt")),
            "url": j.get("hostedUrl") or j.get("applyUrl"),
        })
    return st, out


def fetch_ashby(slug):
    url = "https://api.ashbyhq.com/posting-api/job-board/%s" % urllib.parse.quote(slug)
    st, d = get_json(url)
    if st != 200 or not isinstance(d, dict):
        return st, []
    out = []
    for j in d.get("jobs") or []:
        if j.get("isListed") is False:
            continue
        loc = clean(j.get("location"))
        wt = str(j.get("workplaceType") or "").lower()
        out.append({
            "title": clean(j.get("title")),
            "department": clean(j.get("department") or j.get("team")),
            "location": loc,
            "remote": wt == "remote" or j.get("isRemote") is True or is_remote_text(loc),
            "postedAt": to_iso(j.get("publishedAt")),
            "url": j.get("jobUrl") or j.get("applyUrl"),
        })
    return st, out


def fetch_smartrecruiters(slug):
    out, offset, total = [], 0, None
    st = None
    while True:
        url = "https://api.smartrecruiters.com/v1/companies/%s/postings?limit=100&offset=%d" % (
            urllib.parse.quote(slug), offset)
        st, d = get_json(url)
        if st != 200 or not isinstance(d, dict):
            return st, out
        content = d.get("content") or []
        total = d.get("totalFound", 0)
        for j in content:
            l = j.get("location") or {}
            loc = clean(l.get("fullLocation") or ", ".join(
                x for x in [l.get("city"), l.get("region"), (l.get("country") or "").upper()] if x))
            ident = (j.get("company") or {}).get("identifier") or slug
            out.append({
                "title": clean(j.get("name")),
                "department": clean((j.get("department") or {}).get("label") or (j.get("function") or {}).get("label")),
                "location": loc,
                "remote": bool(l.get("remote")) or is_remote_text(loc),
                "postedAt": to_iso(j.get("releasedDate")),
                "url": "https://jobs.smartrecruiters.com/%s/%s" % (urllib.parse.quote(str(ident)), j.get("id")),
            })
        offset += len(content)
        if not content or offset >= (total or 0):
            break
    return st, out


FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
    "smartrecruiters": fetch_smartrecruiters,
}


def fetch_company(c):
    name, ats, slug = c
    t0 = time.time()
    st, jobs = FETCHERS[ats](slug)
    rows = []
    for j in jobs:
        if not j.get("title") or not j.get("url"):
            continue
        j.update({"company": name, "ats": ats})
        j["engineeringOrAi"] = bool(ENG_AI_RE.search(" ".join(filter(None, [j["title"], j.get("department")]))))
        j["roleFamily"] = role_family(j["title"], j.get("department"))
        rows.append(j)
    return {"company": name, "ats": ats, "slug": slug, "status": st, "jobs": rows,
            "seconds": round(time.time() - t0, 2)}



# ---------------------------------------------------------------- role families
ROLE_FAMILIES = ["Engineering", "AI / ML / Research", "Product & Design", "Sales / GTM",
                 "Operations / Finance / Legal", "Other"]

AI_CORE_RE = re.compile(
    r"\b(machine learning|ml|llms?|research scientist|researcher|research engineer|research|data scien\w*|"
    r"applied scien\w*|deep learning|nlp|computer vision|reinforcement learning|alignment|interpretability|"
    r"pre-?training|post-?training|member of technical staff)\b", re.I)
AI_WORD_RE = re.compile(r"\b(ai|a\.i\.|artificial intelligence|evals?)\b", re.I)
AI_DEPT_RE = re.compile(r"\b(ai|machine learning|ml|research|applied ai|data science)\b", re.I)
ENG_RE = re.compile(
    r"\b(engineer|engineers|engineering|developer|software|swe|sre|devops|infrastructure|architect|"
    r"security|backend|back-end|frontend|front-end|full[- ]?stack|mobile|ios|android|firmware|embedded|"
    r"hardware|robotics|technical staff|qa|it)\b", re.I)
PRODUCT_DESIGN_RE = re.compile(
    r"\b(product manag\w*|product lead|product owner|product operations|product analyst|head of product|"
    r"director of product|designers?|design manager|design lead|ux|ui|user research\w*|creative director)\b", re.I)
GTM_RE = re.compile(
    r"\b(sales|account executive|account manager|account director|accounts? (receivable|payable)|account management|"
    r"business development|bdr|sdr|go[- ]to[- ]market|gtm|marketing|growth|partnerships?|partner manager|"
    r"customer success|customer experience|customer support|customer service|support|solutions? (engineer|consultant|architect)|"
    r"forward deployed|deployment strategist|demand generation|communications|content|copywriter|community|"
    r"enablement|alliances|renewals|deal (strategist|desk|team)|engagement manager|campaign|technical account)\b", re.I)
OPS_RE = re.compile(
    r"\b(operations|operating|ops|finance|financial|accounting|accountant|payroll|tax|treasury|legal|"
    r"counsel|attorney|paralegal|contracts?|compliance|people|recruit\w*|talent|human resources|hr|workplace|"
    r"facilities|administrative|executive assistant|office|procurement|sourcing|supply chain|logistics|"
    r"manufactur\w*|fleet|analyst|strategy|strategist|strategic|chief of staff|program manager|project manager|"
    r"risk|audit|fraud|underwrit\w*|trust|safety|policy|public affairs|external affairs|government|"
    r"privacy|corporate development|revenue operations)\b", re.I)


PEOPLE_RE = re.compile(r"\b(recruit\w*|administrative|executive assistant|people partner|talent)\b", re.I)
GTM_ENG_RE = re.compile(r"\b(solutions? (architect|engineer)s?|forward deployed|sales engineer|field engineer)\b", re.I)


def role_family(title, department):
    """Deterministic role-family classification: title keywords first (in priority order), then department."""
    t = title or ""
    d = department or ""
    both = t + " " + d
    eng = bool(ENG_RE.search(t))
    if PEOPLE_RE.search(t):
        return "Operations / Finance / Legal"
    if GTM_ENG_RE.search(t):
        return "Sales / GTM"
    if AI_CORE_RE.search(t) or (AI_WORD_RE.search(t) and eng):
        return "AI / ML / Research"
    if PRODUCT_DESIGN_RE.search(t) and not eng:
        return "Product & Design"
    if GTM_RE.search(t) and not eng:
        return "Sales / GTM"
    if eng or ENG_RE.search(d):
        if AI_DEPT_RE.search(d) and not GTM_RE.search(t):
            return "AI / ML / Research"
        return "Engineering"
    if GTM_RE.search(t) or (AI_WORD_RE.search(t) and re.search(r"\b(architect|sales|account)\b", t, re.I)):
        return "Sales / GTM"
    if OPS_RE.search(t):
        return "Operations / Finance / Legal"
    if re.search(r"\b(applied ai|ai outcomes|ai architecture)\b", t, re.I):
        return "AI / ML / Research"
    if AI_DEPT_RE.search(d):
        return "AI / ML / Research"
    if PRODUCT_DESIGN_RE.search(d) or re.search(r"\bdesign\b", d, re.I):
        return "Product & Design"
    if GTM_RE.search(d) or re.search(r"\b(gtm|go to market|revenue)\b", d, re.I):
        return "Sales / GTM"
    if OPS_RE.search(d):
        return "Operations / Finance / Legal"
    return "Other"


HISTORY_DAYS = 30
SAME_RUN_HOURS = 3.0
WEEK_MIN_HOURS = 6.5 * 24
WEEK_MAX_HOURS = 8.0 * 24


def _parse(ts):
    try:
        d = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except Exception:
        return None


def load_history(path):
    try:
        with open(path, encoding="utf-8") as f:
            h = json.load(f)
        if isinstance(h, dict) and isinstance(h.get("snapshots"), list):
            return h["snapshots"]
    except Exception:
        pass
    return []


def build_history_and_deltas(updated_at, now, companies, all_jobs):
    """Append this run's per-company / per-role-family counts to docs/history.json and compute deltas.
    Companies whose board failed this run are absent from this snapshot, so their deltas are null."""
    path = os.path.join(DOCS, "history.json")
    snaps = [s for s in load_history(path) if isinstance(s, dict) and s.get("updatedAt")]
    counts = {}
    for c in companies:
        counts[c["company"]] = {f: 0 for f in ROLE_FAMILIES}
    for j in all_jobs:
        counts[j["company"]][j["roleFamily"]] += 1
    snap = {
        "updatedAt": updated_at,
        "total": len(all_jobs),
        "companies": {c: sum(v.values()) for c, v in counts.items()},
        "families": {f: sum(v[f] for v in counts.values()) for f in ROLE_FAMILIES},
        "companyFamilies": counts,
    }
    if snaps:
        last = _parse(snaps[-1]["updatedAt"])
        if last and abs((now - last).total_seconds()) / 3600 < SAME_RUN_HOURS:
            snaps = snaps[:-1]
    snaps.append(snap)
    cutoff = now - dt.timedelta(days=HISTORY_DAYS)
    snaps = [s for s in snaps if (_parse(s["updatedAt"]) or now) >= cutoff]

    prev = snaps[-2] if len(snaps) >= 2 else None
    target = now - dt.timedelta(days=7)
    week = None
    best = None
    for s in snaps[:-1]:
        t = _parse(s["updatedAt"])
        if not t:
            continue
        age_h = (now - t).total_seconds() / 3600
        if WEEK_MIN_HOURS <= age_h <= WEEK_MAX_HOURS:
            gap = abs((t - target).total_seconds())
            if best is None or gap < best:
                best, week = gap, s
    first_at = snaps[0]["updatedAt"]
    span_days = round((now - (_parse(first_at) or now)).total_seconds() / 86400, 2)

    def diff(cur_map, snap_, key):
        if snap_ is None:
            return None
        old = (snap_.get(key) or {}).get(cur_map)
        return None  # placeholder replaced below

    company_deltas = []
    for c in companies:
        name = c["company"]
        cur = c["openRoles"]
        prev_v = (prev.get("companies") or {}).get(name) if prev else None
        week_v = (week.get("companies") or {}).get(name) if week else None
        company_deltas.append({
            "company": name,
            "ats": c["ats"],
            "openRoles": cur,
            "deltaSincePrevRun": (cur - prev_v) if prev_v is not None else None,
            "delta7d": (cur - week_v) if week_v is not None else None,
            "delta7dStatus": "ok" if week_v is not None else "Baseline (tracking)",
            "roleFamilies": {f: {
                "openRoles": counts[name][f],
                "deltaSincePrevRun": (counts[name][f] - prev["companyFamilies"][name][f])
                    if prev and name in (prev.get("companyFamilies") or {}) and f in prev["companyFamilies"][name] else None,
                "delta7d": (counts[name][f] - week["companyFamilies"][name][f])
                    if week and name in (week.get("companyFamilies") or {}) and f in week["companyFamilies"][name] else None,
            } for f in ROLE_FAMILIES},
        })
    company_deltas.sort(key=lambda c: -c["openRoles"])

    fam_rows = []
    for f in ROLE_FAMILIES:
        cur = snap["families"][f]
        prev_v = (prev.get("families") or {}).get(f) if prev else None
        week_v = (week.get("families") or {}).get(f) if week else None
        # Family totals are only comparable when the same set of companies was fetched in both snapshots.
        same_prev = prev is not None and set(prev.get("companies") or {}) == set(snap["companies"])
        same_week = week is not None and set(week.get("companies") or {}) == set(snap["companies"])
        fam_rows.append({
            "roleFamily": f,
            "openRoles": cur,
            "sharePct": round(cur / len(all_jobs) * 100, 1) if all_jobs else None,
            "deltaSincePrevRun": (cur - prev_v) if (same_prev and prev_v is not None) else None,
            "delta7d": (cur - week_v) if (same_week and week_v is not None) else None,
            "delta7dStatus": "ok" if (same_week and week_v is not None) else "Baseline (tracking)",
        })

    total_prev = prev.get("total") if prev and set(prev.get("companies") or {}) == set(snap["companies"]) else None
    total_week = week.get("total") if week and set(week.get("companies") or {}) == set(snap["companies"]) else None
    deltas = {
        "snapshotCount": len(snaps),
        "historyStartAt": first_at,
        "historySpanDays": span_days,
        "previousRunAt": prev["updatedAt"] if prev else None,
        "weekAgoSnapshotAt": week["updatedAt"] if week else None,
        "delta7dStatus": "ok" if week else "Baseline (tracking)",
        "totalOpenRoles": len(all_jobs),
        "totalDeltaSincePrevRun": (len(all_jobs) - total_prev) if total_prev is not None else None,
        "totalDelta7d": (len(all_jobs) - total_week) if total_week is not None else None,
        "roleFamilies": ROLE_FAMILIES,
        "companyDeltas": company_deltas,
        "roleFamilyBreakdown": fam_rows,
        "notes": {
            "roleFamily": "Deterministic keyword rules on job title first, then department. Families: " + ", ".join(ROLE_FAMILIES) + ".",
            "deltaSincePrevRun": "Change in open roles since the previous ~6h snapshot. null until a previous snapshot exists.",
            "delta7d": "Change versus the snapshot closest to 7 days earlier (between 6.5 and 8 days old). null with status 'Baseline (tracking)' until such a snapshot exists; never estimated.",
            "history": "docs/history.json keeps up to 30 days of per-company and per-role-family open-role counts.",
        },
    }
    hist = {
        "description": "Snapshot history of open-role counts per company and per role family (up to 30 days, ~6h cadence). Used for run-over-run and 7-day deltas.",
        "roleFamilies": ROLE_FAMILIES,
        "snapshotCount": len(snaps),
        "snapshots": snaps,
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, path)
    return deltas


def main():
    t0 = time.time()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    updated_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    with ThreadPoolExecutor(6) as ex:
        results = list(ex.map(fetch_company, COMPANIES))

    all_jobs, companies, failed = [], [], []
    for r in results:
        ok = r["status"] == 200 and len(r["jobs"]) > 0
        print("%-12s %-16s %-16s status=%s jobs=%d (%.1fs)" % (
            r["company"], r["ats"], r["slug"], r["status"], len(r["jobs"]), r["seconds"]))
        if not ok:
            failed.append({"company": r["company"], "ats": r["ats"], "slug": r["slug"], "status": str(r["status"])})
            continue
        all_jobs.extend(r["jobs"])
        companies.append({
            "company": r["company"], "ats": r["ats"], "slug": r["slug"],
            "openRoles": len(r["jobs"]),
            "remoteRoles": sum(1 for j in r["jobs"] if j["remote"]),
            "engineeringOrAiRoles": sum(1 for j in r["jobs"] if j["engineeringOrAi"]),
            "newestPostedAt": max((j["postedAt"] for j in r["jobs"] if j["postedAt"]), default=None),
        })

    if len(companies) < 8 or len(all_jobs) < 100:
        print("ERROR: too few live boards (%d) or jobs (%d); keeping previous data." % (len(companies), len(all_jobs)),
              file=sys.stderr)
        return 1

    # de-duplicate on (company, url)
    seen, dedup = set(), []
    for j in all_jobs:
        k = (j["company"], j["url"])
        if k in seen:
            continue
        seen.add(k)
        dedup.append(j)
    all_jobs = dedup

    newest_first = sorted(all_jobs, key=lambda j: (j["postedAt"] or "", j["company"], j["title"]), reverse=True)

    # Build the displayed set: newest PER_COMPANY_MIN per company, then fill by global recency.
    picked, picked_keys, per = [], set(), {}
    for j in newest_first:
        if per.get(j["company"], 0) < PER_COMPANY_MIN:
            picked.append(j)
            picked_keys.add((j["company"], j["url"]))
            per[j["company"]] = per.get(j["company"], 0) + 1
    for j in newest_first:
        if len(picked) >= MAX_ROWS:
            break
        k = (j["company"], j["url"])
        if k not in picked_keys:
            picked.append(j)
            picked_keys.add(k)
    picked = sorted(picked[:MAX_ROWS], key=lambda j: (j["postedAt"] or "", j["company"]), reverse=True)

    fields = ["company", "ats", "title", "department", "roleFamily", "location", "remote", "engineeringOrAi", "postedAt", "url"]
    rows = [{f: j.get(f) for f in fields} for j in picked]

    by_ats = {}
    for c in companies:
        a = by_ats.setdefault(c["ats"], {"ats": c["ats"], "companies": 0, "openRoles": 0})
        a["companies"] += 1
        a["openRoles"] += c["openRoles"]

    week_ago = (now - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    summary = {
        "totalOpenRoles": len(all_jobs),
        "companiesTracked": len(companies),
        "remoteRoles": sum(1 for j in all_jobs if j["remote"]),
        "engineeringOrAiRoles": sum(1 for j in all_jobs if j["engineeringOrAi"]),
        "postedLast7Days": sum(1 for j in all_jobs if j["postedAt"] and j["postedAt"] >= week_ago),
        "displayedRoles": len(rows),
        "byAts": sorted(by_ats.values(), key=lambda a: a["ats"]),
        "byCompany": sorted(companies, key=lambda c: -c["openRoles"]),
    }
    newest = [{f: j.get(f) for f in fields} for j in newest_first[:15]]
    deltas = build_history_and_deltas(updated_at, now, companies, all_jobs)
    summary["roleFamilyBreakdown"] = deltas["roleFamilyBreakdown"]

    os.makedirs(DOCS, exist_ok=True)
    data = {
        "updatedAt": updated_at,
        "source": "Public Greenhouse, Lever, Ashby and SmartRecruiters career-board JSON endpoints",
        "summary": summary,
        "deltas": deltas,
        "companyDeltas": deltas["companyDeltas"],
        "roleFamilyBreakdown": deltas["roleFamilyBreakdown"],
        "newestRoles": newest,
        "jobs": rows,
    }
    meta = {
        "updatedAt": updated_at,
        "generatedInSeconds": round(time.time() - t0, 1),
        "refreshEveryHours": 6,
        "companiesTracked": len(companies),
        "companiesFailed": failed,
        "totalOpenRoles": len(all_jobs),
        "displayedRoles": len(rows),
        "byAts": summary["byAts"],
        "boards": [{"company": c["company"], "ats": c["ats"], "slug": c["slug"], "openRoles": c["openRoles"]}
                   for c in companies],
        "actor": "https://apify.com/cobaltfern/ats-job-feed",
        "mcp": "https://mcp.apify.com/?tools=cobaltfern/ats-job-feed",
        "starterRepo": "https://github.com/cobaltferntools/ats-job-feed-starter",
    }

    def dump(path, obj):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, path)

    dump(os.path.join(DOCS, "data.json"), data)
    dump(os.path.join(DOCS, "meta.json"), meta)
    tmp = os.path.join(DOCS, "data.csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    os.replace(tmp, os.path.join(DOCS, "data.csv"))

    print("TOTAL companies=%d jobs=%d displayed=%d failed=%d in %.1fs" % (
        len(companies), len(all_jobs), len(rows), len(failed), time.time() - t0))
    for a in summary["byAts"]:
        print("  %-16s companies=%d openRoles=%d" % (a["ats"], a["companies"], a["openRoles"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
