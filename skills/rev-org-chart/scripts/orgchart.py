#!/usr/bin/env python3
"""Org chart box: a company's ICP -> a box that charts any person at any company.

Commands (stdlib only):
  check  validate icp.json (the gate: every lane needs an ICP line behind it)
  calls  print the exact Sumble calls for one person, to run it ahead of time
  add    save the responses for one person into runs/
  build  icp.json + runs/ -> orgchart.html, and orgchart-box.json for the account brief
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ASSETS = Path(__file__).resolve().parent.parent / "assets"
# Kept in step with orgchart-box.js.
REL_ATTRS = [
    "name",
    "job_title",
    "job_function",
    "job_level",
    "location",
    "current_employer",
]
PERSON_ATTRS = [*REL_ATTRS, "linkedin_url", "experience"]
ORG_ATTRS = ["employee_count", "industry", "headquarters_country", "subsidiary_ids"]
JOB_ATTRS = ["posted_date", "teams", "projects"]
RANK = {
    "Director": 4,
    "Head": 4,
    "Senior Director": 5,
    "VP": 6,
    "SVP": 7,
    "C-Level": 8,
    "Senior Manager": 3,
    "Manager": 2,
    "Lead": 2,
    "Senior": 1,
    "Any": 0,
}
ROLES = [
    {
        "from": "Director",
        "label": "Likely buyer",
        "why": "Senior enough to own the budget.",
    },
    {
        "from": "Manager",
        "label": "Champion",
        "why": "Runs the work and can push for it inside.",
    },
    {
        "from": "Any",
        "label": "Day-to-day user",
        "why": "Feels the problem and can explain it.",
    },
]
# Openers talk about the person's work, never about how we found them.
OPENER_NO = re.compile(
    r"job post|you'?re hiring|you are hiring|open role|I saw|noticed (that )?you", re.I
)
# A recorder tool on the page may only read.
WRITES = re.compile(
    r"(^|_)(send|share|create|add|update|delete|remove|move|revoke|upload)(_|$)", re.I
)
NOTE_KEYS = {"person_id", "date", "title", "url", "note", "kind"}


def load(path: str | Path) -> Any:
    """Read JSON, including MCP results saved as [{"type": "text", "text": "..."}]."""
    data = json.loads(Path(path).read_text())
    if isinstance(data, list) and data and isinstance(data[0], dict) and "text" in data[0]:
        return json.loads(data[0]["text"])
    return data


def host(url: str | None) -> str:
    h = (urlparse(url if "//" in (url or "") else f"//{url}").hostname or "").lower()
    return h.removeprefix("www.")


def norm(s: str | None) -> str:
    s = unicodedata.normalize("NFD", s or "")
    return re.sub(r"[\u0300-\u036f]", "", s).lower().strip()


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def is_domain(s: str) -> bool:
    return bool(re.fullmatch(r"\S+\.[A-Za-z]{2,}", s))


def has(title: str | None, words: list[str] | None) -> bool:
    return any(
        re.search(rf"(^|[^a-z0-9]){re.escape(norm(w))}([^a-z0-9]|$)", norm(title))
        for w in words or []
    )


def lane_of(cfg: dict, p: dict) -> str | None:
    lanes = [x for x in cfg["lanes"] if not has(p["title"], x.get("exclude"))]
    by_title = next((x for x in lanes if has(p["title"], x["titles"])), None)
    hit = by_title or next(
        (x for x in lanes if p["fn"] and p["fn"] in x.get("match_functions", [])), None
    )
    return hit["id"] if hit else None


# ---------- icp.json ----------


def entities(cfg: dict) -> list[dict]:
    """One headcount per lane, then one entry per tool. The box reads them by position."""
    out = []
    for lane in cfg["lanes"]:
        fns = ",".join("'" + f.replace("'", "''") + "'" for f in lane["functions"])
        out.append(
            {
                "type": "advanced_query",
                "term": f"job_function IN ({fns})",
                "metrics": ["people_count"],
            }
        )
    for t in cfg.get("tools") or []:
        out.append(
            {
                "type": "technology",
                "term": t["slug"],
                "metrics": ["job_post_count", "people_count"],
            }
        )
    return out


def per_lane(cfg: dict) -> int:
    return int(cfg.get("per_lane") or 8)


def credits(cfg: dict) -> int:
    # 25 person with managers and team, 6 per step up, 6 per person found, 5 per job.
    return 25 + 12 + per_lane(cfg) * 6 * len(cfg["lanes"]) + 40 + 2 + 2 * len(entities(cfg))


def problems(cfg: dict) -> tuple[list[str], list[str]]:
    bad: list[str] = []
    warn: list[str] = []
    for k in ("company", "website", "icp_sources", "jobs_query", "lanes"):
        if not cfg.get(k):
            bad.append(f"missing {k}")
    lanes = cfg.get("lanes") or []
    if not 2 <= len(lanes) <= 5:
        bad.append(f"{len(lanes)} lanes: use 2 to 5, one per kind of buyer")
    ids = [x.get("id") for x in lanes]
    if len(set(ids)) != len(ids):
        bad.append("lane ids must be different")
    for x in lanes:
        n = x.get("label") or x.get("id") or "a lane"
        for k in (
            "id",
            "label",
            "icp",
            "play",
            "why",
            "search",
            "titles",
            "functions",
            "uncover",
            "intro",
        ):
            if not x.get(k):
                bad.append(f"{n}: missing {k}")
        if "{first}" not in (x.get("intro") or ""):
            warn.append(f"{n}: the opener should start with {{first}}")
        if OPENER_NO.search(x.get("intro") or ""):
            bad.append(f"{n}: the opener mentions hiring or how you found them")
        if len((x.get("intro") or "").split()) > 55:
            warn.append(f"{n}: the opener is long, keep it under 55 words")
        if not 2 <= len(x.get("uncover") or []) <= 4:
            warn.append(f"{n}: give 2 to 4 things to find out")
    for x in cfg.get("roles") or []:
        if x.get("from") not in RANK or not x.get("label") or not x.get("why"):
            bad.append(
                f"role {x.get('label')}: needs from ({', '.join(RANK)}), label and why"
            )
    if cfg.get("roles") and cfg["roles"][-1].get("from") != "Any":
        bad.append('the last role must have "from": "Any"')
    if len(cfg.get("tools") or []) > 8:
        warn.append("more than 8 tools: keep the ones that change the pitch")
    for r in cfg.get("recorders") or []:
        if not all(r.get(k) for k in ("server", "tool", "args")):
            bad.append(
                "each recorder needs server, tool and args, from the connector's own tools"
            )
        used = [r.get("tool"), (r.get("read") or {}).get("tool")]
        if any(WRITES.search(t or "") for t in used):
            bad.append(f"{r.get('server')}: use only tools that read")
        if r.get("link") and "{id}" not in r["link"]:
            bad.append(f"{r.get('server')}: link needs {{id}}")
    if not cfg.get("example") and "sumble" == norm(cfg.get("company")):
        bad.append("this box is for Sumble's customers and prospects, not for Sumble")
    if not cfg.get("examples"):
        warn.append("no examples: add 2 or 3 people from the top accounts")
    return bad, warn


def checked(path: str) -> dict:
    cfg = load(path)
    bad, _ = problems(cfg)
    if bad:
        sys.exit("fix icp.json first:\n- " + "\n- ".join(bad))
    return cfg


def cmd_check(a: argparse.Namespace) -> None:
    cfg = load(a.icp)
    bad, warn = problems(cfg)
    for m in warn:
        print("warning:", m, file=sys.stderr)
    if bad:
        sys.exit("- " + "\n- ".join(bad))
    print(
        json.dumps(
            {
                "ok": True,
                "lanes": [x["label"] for x in cfg["lanes"]],
                "credits_per_chart": round(credits(cfg), -1),
            }
        )
    )


# ---------- one person ahead of time ----------


def cmd_calls(a: argparse.Namespace) -> None:
    cfg = checked(a.icp)
    where = (
        {"company_domain": host(a.company)}
        if is_domain(a.company)
        else {"company_name": a.company}
    )
    if not a.org_id:
        out: dict[str, Any] = {
            "1 person": {
                "tool": "FindMatchAndEnrichPeople",
                "input": {
                    "people": [{"name": a.name, **where}],
                    "attributes": PERSON_ATTRS,
                    "related_people": {
                        "direction": ["managers", "direct_reports"],
                        "attributes": REL_ATTRS,
                    },
                },
            },
            "next": "run calls again with --org-id = the person's employer organization_id"
            " (no match: the company's own id) and --manager-id = the first manager",
        }
    else:
        ids = [a.org_id]
        out = {
            "2 org": {
                "tool": "FindMatchAndEnrichOrganizations",
                "input": {
                    "organizations": [{"id": a.org_id}],
                    "attributes": ORG_ATTRS,
                    "entities": entities(cfg),
                },
            },
            "3 jobs": {
                "tool": "FindMatchAndEnrichJobs",
                "input": {
                    "organization_ids": ids,
                    "query": f"({cfg['jobs_query']}) AND hiring_period EQ '1yr'",
                    "attributes": JOB_ATTRS,
                    "limit": 8,
                },
            },
            **{
                f"4 lane {x['id']}": {
                    "tool": "SearchPeople",
                    "input": {
                        "organization_ids": ids,
                        "search": x["search"],
                        "attributes": REL_ATTRS,
                        "limit": per_lane(cfg),
                    },
                }
                for x in cfg["lanes"]
            },
        }
        if a.manager_id:
            out["5 one step up (repeat with the new manager until a VP, twice at most)"] = {
                "tool": "FindMatchAndEnrichPeople",
                "input": {
                    "people": [{"person_id": a.manager_id}],
                    "attributes": ["job_title"],
                    "related_people": {"direction": ["managers"], "attributes": REL_ATTRS},
                },
            }
    print(json.dumps(out, indent=1))


def compact(p: dict) -> dict:
    a = p.get("attributes") or {}
    e = a.get("current_employer") or {}
    return {
        "id": p["person_id"],
        "name": a.get("name"),
        "title": a.get("job_title"),
        "fn": a.get("job_function"),
        "level": a.get("job_level"),
        "loc": a.get("location"),
        "since": e.get("start_date"),
        "org": e.get("organization_id"),
        "org_name": e.get("name"),
        "url": p.get("sumble_url"),
    }


def people(items: list | None) -> list[dict]:
    return [
        compact(p)
        for p in items or []
        if p.get("person_id") and (p.get("attributes") or {}).get("name")
    ]


def compact_job(j: dict) -> dict:
    a = j.get("attributes") or {}
    return {
        "title": a.get("title"),
        "date": (a.get("posted_date") or "")[:10],
        "url": j.get("sumble_url"),
        "teams": [
            {"name": t["name"], "url": t.get("sumble_url")} for t in a.get("teams") or []
        ],
        "projects": [
            {"name": p["name"], "goal": p["goal"]}
            for p in a.get("projects") or []
            if p.get("goal")
        ],
    }


def read_notes(path: str, known: set[int]) -> list[dict]:
    notes = load(path)
    for n in notes:
        if set(n) - NOTE_KEYS or not all(
            n.get(k) for k in ("date", "title", "url", "note")
        ):
            sys.exit(f"each note needs date, title, url, note (and person_id, kind): {n}")
        if not str(n["url"]).startswith("https://"):
            sys.exit(f"note without a link to its call: {n['title']}")
        if n.get("person_id") and n["person_id"] not in known:
            sys.exit(f"note for person {n['person_id']}, who is not on this chart")
        if len(n["note"].split()) > 40:
            sys.exit(f"note too long, keep it under 40 words: {n['note'][:60]}...")
        n["kind"] = "met" if n.get("kind") == "met" else "mentioned"
        n.setdefault("person_id", None)
    return notes


def cmd_add(a: argparse.Namespace) -> None:
    cfg = checked(a.icp)
    hit = (
        next((p for p in (load(a.person).get("people") or []) if p.get("person_id")), None)
        if a.person
        else None
    )
    if hit and not (hit.get("attributes") or {}).get("name"):
        hit = None
    rel = (hit or {}).get("related_people") or {}
    org = next(
        (
            o
            for o in load(a.org).get("organizations") or []
            if (o.get("attributes") or {}).get("id")
        ),
        None,
    )
    if not org:
        sys.exit("the org response has no matched company")
    if any(
        p.get("person_id") and not (p.get("attributes") or {}).get("name")
        for v in rel.values()
        for p in v or []
    ):
        sys.exit(
            'related people have no names: ask for "name" in the related_people attributes'
        )
    found: list[dict] = []
    lanes = dict(x.split("=", 1) for x in a.lane or [])
    want = {x["id"] for x in cfg["lanes"]}
    if set(lanes) != want:
        sys.exit(f"pass --lane id=file for each of: {sorted(want)}")
    for x in cfg["lanes"]:
        found += people(load(lanes[x["id"]]).get("people"))
    up = [
        m
        for f in reversed(a.up or [])
        for m in people(
            ((load(f)["people"][0].get("related_people") or {}).get("managers") or [])[:1]
        )
    ]
    managers = people(rel.get("managers"))
    up = [p for p in up if p["id"] not in {m["id"] for m in managers}]
    rec: dict[str, Any] = {
        "name": a.name,
        "company": a.company,
        "at": dt.date.today().isoformat(),
        "person": compact(hit) if hit else None,
        "org": {
            **{k: v for k, v in org["attributes"].items() if v is not None},
            "entities": [
                {k: v for k, v in e.items() if v is not None}
                for e in org.get("entities") or []
            ],
        },
        "up": up,
        "managers": managers,
        "reports": people(rel.get("direct_reports")),
        "found": found,
        "jobs": [compact_job(j) for j in (load(a.jobs).get("jobs") or [])]
        if a.jobs
        else [],
        "notes": [],
    }
    known = {
        p["id"]
        for p in [
            *up,
            *managers,
            *rec["reports"],
            *found,
            *([rec["person"]] if hit else []),
        ]
    }
    if a.notes:
        rec["notes"] = read_notes(a.notes, known)
    if a.outside:
        rec["outside"] = True
    out = Path(a.icp).resolve().parent / "runs" / f"{slug(a.name)}-{slug(a.company)}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    print(json.dumps({"saved": str(out), **summary(cfg, rec)}, indent=1))


def summary(cfg: dict, r: dict) -> dict:
    inside = {r["org"]["id"], *(r["org"].get("subsidiary_ids") or [])}
    seen: dict[int, dict] = {
        p["id"]: p for p in [*r["reports"], *r["found"]] if p["org"] in inside
    }
    lanes = {x["id"]: 0 for x in cfg["lanes"]}
    for p in seen.values():
        if k := lane_of(cfg, p):
            lanes[k] += 1
    return {
        "person": r["person"] and f"{r['person']['name']}, {r['person']['title']}",
        "person_lane": r["person"] and lane_of(cfg, r["person"]),
        "managers_up": len(r["up"]) + len(r["managers"][:1]),
        "people_by_lane": lanes,
        "dropped": [
            f"{p['name']}: {p['title']} ({p['org_name']})"
            for p in r["found"]
            if p["org"] not in inside or not lane_of(cfg, p)
        ],
        "jobs": len(r["jobs"]),
        "call_notes": len(r["notes"]),
    }


# ---------- build ----------


def safe_json(data: Any) -> str:
    return (
        json.dumps(data, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def cmd_build(a: argparse.Namespace) -> None:
    cfg = checked(a.icp)
    home = Path(a.icp).resolve().parent
    runs = [load(p) for p in sorted((home / "runs").glob("*.json"))]
    key = lambda r: f"{norm(r['name'])}|{norm(r['company'])}"  # noqa: E731
    _, notes = problems(cfg)
    order = [key(e) for e in cfg.get("examples") or []]
    if missing := [k for k in order if k not in {key(r) for r in runs}]:
        notes.append(f"examples not run yet: {missing}")
    inside = sorted(
        (r for r in runs if not r.get("outside")),
        key=lambda r: order.index(key(r)) if key(r) in order else 99,
    )
    ents = entities(cfg)
    for r in runs:
        got = [(e.get("type"), e.get("term")) for e in r["org"]["entities"]]
        if got != [(e["type"], e["term"]) for e in ents]:
            sys.exit(f"{r['name']} was run with older ICP lanes: run it again")
        s = summary(cfg, r)
        if not r["person"]:
            notes.append(
                f"{r['name']}: no person matched"
                + ("" if r.get("outside") else ", pick another example")
            )
        elif not s["person_lane"] and not r.get("outside"):
            notes.append(
                f"{r['name']} is outside every lane: fine as a test, a weak example"
            )
        for lane, n in s["people_by_lane"].items():
            if not n:
                notes.append(
                    f"{r['company']}: nobody in lane '{lane}', check its search and titles"
                )
    data = {
        **{
            k: cfg[k]
            for k in ("company", "website", "prepared_for", "connector", "jobs_query")
            if cfg.get(k)
        },
        "example": bool(cfg.get("example")),
        "per_lane": per_lane(cfg),
        "new_months": cfg.get("new_months") or 6,
        "customers": [host(c) for c in cfg.get("customers") or []],
        "roles": [
            {"label": x["label"], "why": x["why"], "rank": RANK[x["from"]]}
            for x in cfg.get("roles") or ROLES
        ],
        "lanes": [
            {
                k: x[k]
                for k in (
                    "id",
                    "label",
                    "play",
                    "why",
                    "search",
                    "titles",
                    "match_functions",
                    "exclude",
                    "uncover",
                    "intro",
                )
                if x.get(k)
            }
            for x in cfg["lanes"]
        ],
        "tools": [{"label": t["label"], "slug": t["slug"]} for t in cfg.get("tools") or []],
        "entities": ents,
        "recorders": cfg.get("recorders") or [],
        "credits": round(credits(cfg), -1),
        "examples": [{"name": r["name"], "company": r["company"]} for r in inside],
        "results": {key(r): {k: v for k, v in r.items() if k != "outside"} for r in inside},
        "internal": any(r["notes"] for r in inside),
    }
    css, js = (
        (ASSETS / "orgchart-box.css").read_text(),
        (ASSETS / "orgchart-box.js").read_text(),
    )
    page = (ASSETS / "orgchart-page.html").read_text()
    for mark, text in (
        ("/*__ORGCHART_CSS__*/", css),
        ("/*__ORGCHART_JS__*/", js),
        ("/*__ORGCHART_DATA__*/null", safe_json(data)),
        ("<title>Org chart</title>", f"<title>Sumble × {cfg['company']} org chart</title>"),
    ):
        assert page.count(mark) == 1, f"template should hold {mark} once"
        page = page.replace(mark, text)
    out = Path(a.out_dir or home)
    (out / "orgchart.html").write_text(page)
    (out / "orgchart-box.json").write_text(
        json.dumps({"data": data, "css": css, "js": js}, ensure_ascii=False)
    )
    for n in notes:
        print("warning:", n, file=sys.stderr)
    tools: dict[str, set[str]] = {
        cfg.get("connector") or "Sumble": {
            "FindMatchAndEnrichPeople",
            "FindMatchAndEnrichOrganizations",
            "SearchPeople",
            "FindMatchAndEnrichJobs",
        }
    }
    for r in cfg.get("recorders") or []:
        tools.setdefault(r["server"], set()).update(
            {r["tool"], *([r["read"]["tool"]] if r.get("read") else [])}
        )
    declare: dict[str, Any] = {
        "mcp": {"servers": [{"server": s, "tools": sorted(t)} for s, t in tools.items()]}
    }
    if cfg.get("recorders"):
        declare["sample"] = {}
    print(
        json.dumps(
            {
                "page": str(out / "orgchart.html"),
                "for_brief": str(out / "orgchart-box.json"),
                "examples": data["examples"],
                "credits_per_chart": data["credits"],
                "includes_call_notes": data["internal"],
                "declare": declare,
                "warnings": len(notes),
            },
            indent=1,
        )
    )


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(required=True)

    def cmd(name: str, fn: Any, helps: str) -> argparse.ArgumentParser:
        s = sub.add_parser(name, help=helps)
        s.add_argument("--icp", required=True, help="icp.json")
        s.set_defaults(fn=fn)
        return s

    cmd("check", cmd_check, "validate icp.json")
    s = cmd("calls", cmd_calls, "print the Sumble calls for one person")
    s.add_argument("--name", required=True)
    s.add_argument("--company", required=True, help="company name or website")
    s.add_argument("--org-id", type=int, help="second round: the company to chart")
    s.add_argument(
        "--manager-id", type=int, help="second round: the first manager, to climb from"
    )
    s = cmd("add", cmd_add, "save one person's responses")
    s.add_argument("--name", required=True)
    s.add_argument("--company", required=True)
    s.add_argument("--person", help="leave out when nobody matched")
    s.add_argument("--org", required=True)
    s.add_argument("--jobs")
    s.add_argument("--lane", action="append", metavar="ID=FILE", help="once per lane")
    s.add_argument("--up", action="append", help="each step up, nearest manager first")
    s.add_argument(
        "--notes",
        help="call notes: [{person_id, date, title, url, note, kind: met|mentioned}]",
    )
    s.add_argument(
        "--outside", action="store_true", help="a test person: checked, not shown"
    )
    s = cmd("build", cmd_build, "build the page and the brief box")
    s.add_argument("--out-dir")
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
