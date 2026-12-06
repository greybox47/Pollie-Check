"""Gatekeeper: decides whether freshly built data may go live.

Exit code 0 = publish. Exit code 1 = stop; the site keeps its last good version
and GitHub emails the repo owner that the run failed, with the reasons below.

  python pipeline/check.py            data checks only (works offline)
  python pipeline/check.py --links    also opens every link and checks bill page titles
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.parse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_OUT, PUBLIC_OUT, ROOT, fetch, load_config, load_evidence  # noqa: E402

fails: list[str] = []
warns: list[str] = []


def fail(msg):
    fails.append(msg)


def warn(msg):
    warns.append(msg)


def norm(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def check_people(site):
    P = site["people"]
    ev = load_evidence("aph", "members")["data"]
    if len(P) != len(ev["list"]):
        fail(f"Site has {len(P)} people but Parliament lists {len(ev['list'])}.")
    c = Counter(p["chamber"] for p in P)
    if not 140 <= c["house"] <= 151:
        fail(f"House count {c['house']} is outside 140-151.")
    if not 70 <= c["senate"] <= 76:
        fail(f"Senate count {c['senate']} is outside 70-76.")
    slugs = Counter(p["slug"] for p in P)
    for s, n in slugs.items():
        if n > 1:
            fail(f"Two people share the page address '{s}'.")
    aph_party = {it["href"].split("MPID=")[-1]: (it["fields"].get("Party") or [""])[0] for it in ev["list"]}
    for p in P:
        if not p["party"] or not p["aph"]["url"]:
            fail(f"{p['name']}: missing party or Parliament link.")
        if aph_party.get(p["mpid"]) != p["partyFull"]:
            fail(f"{p['name']}: party '{p['partyFull']}' differs from Parliament's '{aph_party.get(p['mpid'])}'.")
        if p["chamber"] == "house" and not p["electorate"]:
            fail(f"{p['name']}: House member without an electorate.")


def check_votes(site):
    P = site["people"]
    div_ids = {}
    for iss in site["issues"]:
        for ch in ("house", "senate"):
            for d in iss[ch]["divisions"]:
                div_ids[d["id"]] = (iss["id"], ch, d)
                if not d.get("url") or not d.get("stage"):
                    fail(f"{iss['id']} {d['id']}: vote without a link or stage.")
                if not d.get("question") and "edited" not in d.get("checked", "") and "heading" not in d.get("checked", ""):
                    warn(f"{iss['id']} {d['id']}: question asked not captured.")
    tally = Counter()
    for p in P:
        for iid, v in p["votes"].items():
            if v["vote"] in ("Yes", "No", "Absent"):
                if v.get("division") not in div_ids:
                    fail(f"{p['name']} has a vote on {iid} with no matching official record.")
                    continue
                tally[(v["division"], v["vote"])] += 1
                _, ch, _d = div_ids[v["division"]]
                if ch != v["chamber"]:
                    fail(f"{p['name']}: vote stored for the wrong chamber on {iid}.")
    for did, (iid, ch, d) in div_ids.items():
        # people in Parliament today can never outnumber the official count
        for k, key in (("Yes", "yes"), ("No", "no"), ("Absent", "absent")):
            if tally[(did, k)] > d[key]:
                fail(f"{did}: {tally[(did, k)]} current members shown '{k}' but the official record has {d[key]}.")
        ev = load_evidence("tvfy", did.replace("/", "_"))["data"]
        counts = Counter(v[2] for v in ev["votes"])
        if (counts["Yes"], counts["No"], counts["Absent"]) != (d["yes"], d["no"], d["absent"]):
            fail(f"{did}: totals on the site don't match the saved official record.")


def check_pay(site):
    rules = load_config("pay_rules.json")
    base = rules["base_salary"]["amount"]
    for p in site["people"]:
        pay = p["pay"]
        parts = base + (pay["ministerial"]["amount"] if pay["ministerial"] else 0) + (pay["officeHolder"]["amount"] if pay["officeHolder"] else 0)
        if parts != pay["total"]:
            fail(f"{p['name']}: pay parts don't add up to the total.")
        if pay["officeHolder"] and pay["officeHolder"]["amount"] % 10:
            fail(f"{p['name']}: office pay not rounded up to $10 (s 9(6)).")
        if pay["electorateAllowance"]["amount"] is None:
            fail(f"{p['name']}: no electorate allowance (area missing).")
        if pay["unconfirmedRoles"]:
            warn(f"{p['name']}: pay rule not confirmed for: {'; '.join(pay['unconfirmedRoles'])}")


def check_interests(site):
    for p in site["people"]:
        it = p["interests"]
        if not it:
            warn(f"{p['name']}: no interests statement found on the register.")
            continue
        url = it["url"]
        m = re.search(r"/members/([A-Za-z0-9]+)/", url) or re.search(r"Senators_Interests_Register/([A-Za-z0-9]+)$", url)
        if m:
            if m.group(1).lower() != p["mpid"].lower():
                fail(f"{p['name']}: interests link belongs to someone else ({url}).")
        else:
            fname = urllib.parse.unquote(url.split("/")[-1].split("?")[0]).lower()
            last = norm(p["name"].split()[-1])
            if last[:5] not in norm(fname):
                fail(f"{p['name']}: interests file '{fname}' does not carry their name.")
        if it.get("file"):
            f = PUBLIC_OUT / it["file"]
            if not f.exists():
                fail(f"{p['name']}: interests file missing.")
                continue
            d = json.loads(f.read_text())
            if d.get("source") != url:
                fail(f"{p['name']}: interests file was read from a different statement.")
            counts = {c["label"]: c["count"] for c in d["cats"]}
            for label, n, *_ in it.get("counts") or []:
                if counts.get(label) != n:
                    fail(f"{p['name']}: at-a-glance count for {label} doesn't match the list.")
        elif it["kind"] == "house-pdf":
            warn(f"{p['name']}: House statement not read yet (link only).")
    copies = check_transcriptions(site)
    try:
        hs = load_evidence("registers", "house_statements")["data"]["statements"]
    except FileNotFoundError:
        fail("House statements were never read.")
        return
    for url, h in hs.items():
        if h.get("error"):
            warn(f"could not read House statement {url}: {h['error'][:80]}")
            continue
        if h.get("scanned"):
            if not any(t["source"].split("?")[0].lower() == url.split("?")[0].lower() for t in copies):
                warn(f"House statement {url.split('/')[-1].split('?')[0]} is pictures only and has no hand copy yet "
                     f"(shown as a link). Copy it into config/transcriptions/.")
            continue
        cov = h.get("coverage", {})
        if cov.get("words_in_tables") != cov.get("words_kept"):
            fail(f"House statement {url}: {cov.get('words_in_tables')} words in the tables but {cov.get('words_kept')} kept.")
        for w in h.get("warnings", []):
            warn(f"House statement {url.split('/members/')[-1].split('/')[0]}: {w[:110]}")


SECTION_NUMBERS = {"1", "2i", "2ii", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14"}


def check_transcriptions(site):
    """The hand copies of picture-only House statements (config/transcriptions/). Each must be complete
    and sound, and must still be the file Parliament publishes: when Parliament replaces the file (a new
    ?rev= number), the copy may be missing the newest changes, so this warns every week until the new
    pages are copied."""
    copies = []
    for f in sorted((ROOT / "config" / "transcriptions").glob("*.json")):
        t = json.loads(f.read_text(encoding="utf-8"))
        copies.append(t)
        name = t.get("name", f.stem)
        for k in ("source", "pages", "transcribed", "how", "checked", "sections", "alterations"):
            if k not in t:
                fail(f"hand copy {f.name}: missing '{k}'.")
        pages = int(t.get("pages") or 0)
        for sec, items in t.get("sections", {}).items():
            if sec not in SECTION_NUMBERS:
                fail(f"hand copy {f.name}: unknown section '{sec}'.")
            for it in items:
                if it.get("who") not in ("self", "partner", "children"):
                    fail(f"hand copy {f.name} section {sec}: who is '{it.get('who')}'.")
                if not (1 <= int(it.get("page") or 0) <= pages):
                    fail(f"hand copy {f.name} section {sec}: page {it.get('page')} is not in the form.")
                if not it.get("fields") or any(not v.strip() for _, v in it["fields"]):
                    fail(f"hand copy {f.name} section {sec}: an entry is empty.")
        for a in t.get("alterations", []):
            if not re.match(r"\d{2}/\d{2}/\d{4}$", a.get("date", "")):
                fail(f"hand copy {f.name}: change on page {a.get('page')} has no clear date ({a.get('date')}).")
            if not re.match(r"\s*(\d+)\.", a.get("item", "")) or re.match(r"\s*(\d+)", a["item"]).group(1) not in SECTION_NUMBERS:
                fail(f"hand copy {f.name}: change on page {a.get('page')} has no item number.")
            if a.get("type") not in ("add", "remove") or not a.get("details", "").strip():
                fail(f"hand copy {f.name}: change on page {a.get('page')} is incomplete.")
            if not (1 <= int(a.get("page") or 0) <= pages):
                fail(f"hand copy {f.name}: change page {a.get('page')} is not in the form.")
        p = next((x for x in site["people"] if x["mpid"] == t.get("mpid")), None)
        if not p:
            warn(f"hand copy {f.name}: {name} is not in Parliament any more.")
            continue
        it = p.get("interests") or {}
        if it.get("kind") != "house-transcribed":
            warn(f"hand copy {f.name}: not used for {name} (Parliament may now publish the statement as text).")
            continue
        rev = lambda u: (re.search(r"[?&]rev=([0-9a-f]+)", u or "", re.I) or [None, ""])[1].lower()
        if rev(t["source"]) != rev(it["url"]):
            warn(f"{name}: Parliament has replaced the scanned form since it was copied on {t['transcribed']} "
                 f"(was rev {rev(t['source'])[:8]}, now rev {rev(it['url'])[:8]}). Copy the new pages into {f.name}.")
    return copies


def check_expenses(site):
    for p in site["people"]:
        qs = [q["q"] for q in p["expenses"]["quarters"]]
        if len(qs) != len(set(qs)):
            fail(f"{p['name']}: a spending quarter appears twice.")
        for q in p["expenses"]["quarters"]:
            if abs(sum(q["cats"].values()) - q["total"]) > 1:
                fail(f"{p['name']} {q['q']}: spending categories don't add up to the total.")


def previous_site():
    try:
        raw = subprocess.run(["git", "show", "HEAD:src/data/site.json"], cwd=ROOT, capture_output=True, check=True).stdout
        return json.loads(raw)
    except Exception:
        return None


def check_big_change(site):
    old = previous_site()
    if not old:
        return
    o = {p["mpid"]: p for p in old["people"]}
    n = {p["mpid"]: p for p in site["people"]}
    moved = len(set(o) ^ set(n))
    changed = sum(1 for k in set(o) & set(n) if o[k]["party"] != n[k]["party"] or o[k]["pay"]["total"] != n[k]["pay"]["total"])
    if moved > 8 or changed > 0.10 * len(n):
        msg = f"Big change since last version: {moved} people added/removed, {changed} with party or pay changes."
        if "--allow-big-change" in sys.argv:
            warn(msg + " (allowed by hand)")
        else:
            fail(msg + " Held for a human look. Re-run with 'allow big change' ticked if it's right.")


def check_super(site):
    rules = site["meta"].get("super")
    if not rules:
        fail("Super rules missing from the site data.")
        return
    base = site["meta"]["pay"]["base"]
    rate = rules["psa2004"]["rate_pct"]
    excluded = rules["pcss"]["excluded_portion_of_base"]["amount"]
    pmax = rules["pcss"]["pension_pct"]["max"]
    for p in site["people"]:
        s = p["super"]
        if s["scheme"] is None:
            warn(f"{p['name']}: super scheme unknown ({s.get('text', '')[:60]}).")
            continue
        if s.get("firstElectedSource") not in (None, "aph"):
            warn(f"{p['name']}: first-elected year comes from a hand-checked override, not Parliament's service record.")
        if s["scheme"] in ("PSA2004", "BOTH"):
            a = s.get("psa") or {}
            if a.get("salary") != p["pay"]["total"]:
                fail(f"{p['name']}: super worked out on {a.get('salary')} but pay total is {p['pay']['total']}.")
            if a.get("amount") != round(p["pay"]["total"] * rate / 100):
                fail(f"{p['name']}: super amount {a.get('amount')} is not {rate}% of pay.")
        if s["scheme"] == "PCSS":
            c = s.get("pcss") or {}
            if c.get("superSalary") != base - excluded:
                fail(f"{p['name']}: PCSS super salary {c.get('superSalary')} is not base {base} minus {excluded}.")
            if c.get("pensionPct") is not None:
                if c["pensionPct"] > pmax:
                    fail(f"{p['name']}: pension {c['pensionPct']}% is above the {pmax}% maximum.")
                if c.get("pension") != round(c["superSalary"] * c["pensionPct"] / 100):
                    fail(f"{p['name']}: pension amount doesn't match {c['pensionPct']}% of super salary.")
            if not (s.get("firstElected") or 9999) < int(rules["pcss"]["closed"][:4]) + 1:
                fail(f"{p['name']}: on the old scheme but first elected {s.get('firstElected')}.")


def check_law_links(site):
    """Each Act we link must open that Act (a wrong legislation.gov.au id once pointed at a different law)."""
    rules = site["meta"].get("super") or {}
    for key, src in (rules.get("sources") or {}).items():
        m = re.search(r"([A-Z][A-Za-z ]+ Act \d{4})", src["label"])
        if "legislation.gov.au" in src["url"] and m:
            html = fetch(src["url"])
            title = (re.search(r"<title>([^<]+)", html) or [None, ""])[1]
            if norm(m.group(1)) in norm(html[:500000]):
                continue
            if re.search(r"Act \d{4}", title):
                fail(f"super source '{key}' should open {m.group(1)} but opens '{title.strip()[:80]}'.")
            else:
                warn(f"super source '{key}': couldn't confirm the page is {m.group(1)} (page gave no Act name).")


def check_links(site):
    urls = set()

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and x.startswith("http"):
            urls.add(x)
    walk({k: v for k, v in site.items() if k != "people"})
    for p in site["people"]:
        urls.add(p["aph"]["url"])
        if p["interests"]:
            urls.add(p["interests"]["url"])
    urls = {u for u in urls if "parlinfo.aph.gov.au" not in u}  # ParlInfo search links are slow; Hansard is also linked via the debate page

    def probe(u):
        try:
            fetch(u, pause=0.2, tries=2)
            return u, None
        except Exception as e:  # noqa: BLE001
            return u, str(e)[:120]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for u, err in pool.map(probe, sorted(urls)):
            if err:
                fail(f"Link does not open: {u} ({err})")
    for iss in site["issues"]:
        html = fetch(iss["aphUrl"])
        title = (re.search(r"<title>([^<]+)", html) or [None, ""])[1]
        if norm(iss["bill"].replace("[No. 2]", ""))[:40] not in norm(title):
            fail(f"{iss['id']}: bill link opens '{title.strip()[:80]}', not '{iss['bill']}'.")


def main():
    site = json.loads((DATA_OUT / "site.json").read_text(encoding="utf-8"))
    for f in (check_people, check_votes, check_pay, check_interests, check_expenses, check_super, check_big_change):
        f(site)
    if "--links" in sys.argv:
        check_links(site)
        check_law_links(site)
    report = {"ok": not fails, "fails": fails, "warnings": warns}
    (ROOT / "check-report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"CHECKS: {'PASS' if not fails else 'FAIL'} - {len(fails)} problems, {len(warns)} warnings")
    for x in fails:
        print("  FAIL:", x)
    for x in warns[:60]:
        print("  note:", x)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
