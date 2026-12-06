"""Builder: turn the saved evidence into the website's data.

Every fact written here carries the link it came from and the date the source
was checked. Nothing is typed in by hand except the rules in config/.
Output: src/data/site.json (everything the pages need) and
        public/data/interests/<slug>.json (senators' full statements, loaded on demand).
"""
from __future__ import annotations

import json as _json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (DATA_OUT, PUBLIC_OUT, list_evidence, load_config,  # noqa: E402
                    load_evidence, now_iso, slugify, write_json)

APH = "https://www.aph.gov.au"
TVFY = "https://theyvoteforyou.org.au"

STATES = {"New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD", "Western Australia": "WA",
          "South Australia": "SA", "Tasmania": "TAS", "Australian Capital Territory": "ACT", "Northern Territory": "NT"}
PARTY_SHORT = {
    "Australian Labor Party": "Labor", "Liberal Party of Australia": "Liberal",
    "Liberal National Party of Queensland": "LNP", "The Nationals": "Nationals", "Australian Greens": "Greens",
    "One Nation": "One Nation", "Independent": "Independent", "Katter's Australian Party": "Katter's Australian Party",
    "Centre Alliance": "Centre Alliance", "United Australia Party": "United Australia", "Jacqui Lambie Network": "Jacqui Lambie Network",
    "Country Liberal Party": "Country Liberal", "Australia's Voice": "Australia's Voice",
}
NICK = {"tony": "anthony", "andy": "andrew", "matt": "matthew", "dan": "daniel", "pat": "patrick", "jim": "james",
        "ed": "edward", "tim": "timothy", "mike": "michael", "nick": "nicholas", "sam": "samuel", "dave": "david",
        "raff": "raffaele", "llew": "llewellyn", "steph": "stephanie", "jess": "jessica", "rob": "robert",
        "josh": "joshua", "zhi": "zhi", "ash": "ashvini", "ali": "alison", "kate": "katherine", "libby": "elizabeth"}


def norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def first_ok(a: str, b: str) -> bool:
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    if a[:3] == b[:3]:
        return True
    return NICK.get(a, a)[:3] == NICK.get(b, b)[:3]


def clean_name(n: str) -> str:
    n = re.sub(r"\b(MP|AM|AO|OAM|CSC|KC|SC|RFD|CF|PSM|DSC|MC|OBE)\b,?", "", n)
    n = re.sub(r"^(Senator\s+)?(the\s+)?(Hon\s+)?(Dr\s+|Mr\s+|Mrs\s+|Ms\s+|Miss\s+|Professor\s+)?", "", n.strip())
    n = re.sub(r"^(Senator|Dr|Mr|Mrs|Ms)\s+", "", n)
    return re.sub(r"\s+", " ", n).strip(" ,")


def strip_from(s: str) -> str:
    return re.sub(r"\s+from [\d.]+\.?$", "", s).strip().rstrip(".")


# ---------------------------------------------------------------- members
def build_people():
    ev = load_evidence("aph", "members")
    checked = ev["fetched"][:10]
    data = ev["data"]
    people = []
    for item in data["list"]:
        prof = data["profiles"][item["href"]]
        mpid = item["href"].split("MPID=")[-1]
        name = clean_name(item["name"])
        party_full = (item["fields"].get("Party") or [""])[0]
        where = (item["fields"].get("For") or [""])[0]
        chamber = item["chamber"]
        if chamber == "house":
            electorate, state_full = [x.strip() for x in where.split(",", 1)] if "," in where else (where, "")
        else:
            electorate, state_full = None, where
        area = next((x for x in prof["electorate"] if x.startswith("Area:")), None)
        area_km2 = None
        if area:
            m = re.search(r"([\d,]+(?:\.\d+)?)\s*Sq", area)
            area_km2 = float(m.group(1).replace(",", "")) if m else None
        born = next((x for x in prof["personal"] if x.startswith("Born")), None)
        roles = []
        for x in prof["top"].get("Positions", []):
            roles.append(x)
        roles = [re.sub(r"\s*\(\s*\)\s*$", "", r).strip() for r in roles]
        for x in prof["ministerial"] + prof["parl_positions"] + prof["party_positions"]:
            if "Served:" in x:
                continue
            roles.append(re.sub(r"\s*\(\s*\)\s*$", "", strip_from(x)).strip())
        seen, roles_u = set(), []
        for r in roles:
            k = r.lower()
            if k not in seen:
                seen.add(k)
                roles_u.append(r)
        people.append({
            "mpid": mpid,
            "slug": slugify(name),
            "name": name,
            "chamber": chamber,
            "party": PARTY_SHORT.get(party_full, party_full),
            "partyFull": party_full,
            "electorate": electorate,
            "state": STATES.get(state_full, state_full),
            "stateFull": state_full,
            "aph": {"url": APH + item["href"], "checked": checked},
            "service": prof["service"],
            "born": born.replace("Born: ", "") if born else None,
            "electorateAreaKm2": area_km2,
            "roles": roles_u,
            "ministerialCurrent": [strip_from(x) for x in prof["ministerial"]],
            "partyPositionsCurrent": [strip_from(x) for x in prof["party_positions"] if "Served:" not in x],
        })
    # unique slugs
    c = Counter(p["slug"] for p in people)
    for p in people:
        if c[p["slug"]] > 1:
            p["slug"] = f"{p['slug']}-{norm(p['electorate'] or p['state'])}"
    return people, checked


def federal_service(service: list[str]) -> str:
    return " ".join(s for s in service if not re.match(r"^(State|Territory):", s))


def first_elected(service: list[str]):
    """Earliest federal entry year from Parliament's 'Parliamentary service' text."""
    text = re.sub(r"Act \d{4}", "", federal_service(service))  # e.g. 'Commonwealth Electoral Act 1918' is not a year of service
    years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", text)]
    return min(years) if years else None


def has_break(service: list[str]) -> bool:
    """True if federal service stopped and later restarted (defeated, retired, resigned - not to switch chambers)."""
    t = federal_service(service)
    return bool(re.search(r"Defeated|Retired|Did not contest|Resigned(?! [\d.]+ to contest)", t))


# ---------------------------------------------------------------- pay
def compute_pay(person, rules, party_counts, conflicted=frozenset()):
    base = rules["base_salary"]["amount"]
    items = rules["office_holder"]["items"]
    lgp = rules["senate_lgp_subjects"]
    no_extra = [re.compile(p) for p in rules["no_extra_pay_roles"]["patterns"]]
    ministerial = rules["ministerial"]
    lines, unconfirmed, nopay = [], [], []
    s11 = []  # (item, title)
    min_codes = set()
    shadow = None
    chamber = person["chamber"]
    pc = party_counts.get(person["partyFull"], {"total": 0, "senate": 0, "house": 0})
    minority = (person["party"] not in ("Labor", "Liberal", "LNP", "Nationals", "Country Liberal", "Independent")
                and pc["total"] >= 5)

    roles = person["roles"]
    mins = set(person["ministerialCurrent"])
    is_cabinet = "Cabinet Minister" in mins
    mgbs = any(r == "Manager of Government Business in the Senate" for r in roles)
    house_deputy = "Deputy Leader of the Opposition in the House of Representatives" in roles
    for r in roles:
        rl = r.strip()
        if rl == "Deputy Leader of the Opposition" and house_deputy:
            continue  # Parliament lists the House deputy under this short title too; their own office is the one below
        # ---- ministers (paid under s 66 of the Constitution, rates from the Tribunal's report)
        if rl == "Prime Minister":
            min_codes.add("pm"); continue
        if rl == "Deputy Prime Minister":
            min_codes.add("dpm"); continue
        if rl == "Treasurer":
            min_codes.add("treasurer"); continue
        if rl == "Leader of the Government in the Senate":
            min_codes.add("senate_leader"); continue
        if rl == "Leader of the House":
            min_codes.add("leader_house"); continue
        if rl in ("Cabinet Minister", "Manager of Government Business in the Senate"):
            continue
        if rl in mins or re.match(r"^(Minister (for|of)|Attorney-General$|Special Minister of State$|Vice-President of the Executive Council$|Assistant Treasurer$|Assistant Minister|Cabinet Secretary$)", rl):
            if re.match(r"^Assistant Minister", rl):
                min_codes.add("ps")
            elif rl == "Cabinet Secretary":
                min_codes.add("cabsec")
            else:
                min_codes.add("minister")
            continue
        # ---- shadow ministry
        if rl == "Shadow Cabinet Minister":
            shadow = "cabinet"; continue
        if re.match(r"^Shadow (Minister for|Treasurer$|Attorney-General$|Special Minister of State$)", rl):
            shadow = shadow or "minister"; continue
        # ---- Tribunal table (s 11)
        it = match_s11(rl, chamber, person, pc, minority, lgp)
        if it and it[0] in conflicted:
            unconfirmed.append(rl + " (Parliament lists more than one person in this single office)")
            continue
        if it:
            if it[0] == "none":
                nopay.append(rl)
            else:
                s11.append((it[0], rl))
            continue
        if any(p.search(rl) for p in no_extra):
            nopay.append(rl); continue
        unconfirmed.append(rl)

    # ---- ministerial salary: the highest rate for the offices held
    min_line = None
    if min_codes:
        if "minister" in min_codes or "cabsec" in min_codes:
            if is_cabinet:
                min_codes.add("cabinet_mgbs" if mgbs else "cabinet")
            else:
                min_codes.add("minister_mgbs" if mgbs else "minister")
        if min_codes == {"ps"} and mgbs:
            min_codes.add("ps_mgbs")
        if min_codes == {"cabsec"}:
            unconfirmed.append("Cabinet Secretary")
            min_codes = set()
        rated = [(ministerial[c][1], c) for c in min_codes if c in ministerial]
        if rated:
            pct, code = max(rated)
            min_line = {"role": ministerial[code][0], "pct": pct, "amount": round(base * pct / 100),
                        "source": "ministerial"}

    # ---- office holder salary (each office counts once)
    seen_items, dedup = set(), []
    for i, t in s11:
        if i not in seen_items:
            seen_items.add(i)
            dedup.append((i, t))
    s11 = dedup
    big_office = any(items[i][1] > 25 for i, _ in s11)
    leader_unconfirmed = any(re.match(r"^(Leader of the Nationals|Deputy Leader of the National Party)", u) or "more than one person" in u
                             for u in unconfirmed)
    oh_line = None
    if shadow and leader_unconfirmed:
        unconfirmed.append("Shadow ministry pay (depends on the role above)")
    elif shadow and not big_office:
        pct = rules["office_holder"]["shadow_cabinet_pct"] if shadow == "cabinet" else rules["office_holder"]["shadow_minister_pct"]
        oh_line = {"role": "Shadow Cabinet Minister" if shadow == "cabinet" else "Shadow Minister", "pct": pct,
                   "items": [], "clause": "s 9(3)",
                   "note": "Assumes they are named in the Opposition Leader's shadow ministry notice to the Clerks (not published)."}
        nopay.extend(t for _, t in s11)  # replaced by the flat shadow rate
    elif s11:
        pct = sum(items[i][1] for i, _ in s11)
        oh_line = {"role": " + ".join(t for _, t in s11), "pct": pct, "clause": "s 9(2) and s 11",
                   "items": [{"item": i, "office": items[i][0], "pct": items[i][1], "role": t} for i, t in s11]}
    if oh_line:
        amt = base * oh_line["pct"] / 100
        oh_line["amount"] = int(math.ceil(amt / 10.0) * 10)

    # ---- electorate allowance
    ea = rules["electorate_allowance"]
    if chamber == "senate":
        allowance = {"amount": ea["senator"], "basis": "All senators", "clause": ea["clause"]}
    elif person["electorateAreaKm2"] is not None:
        a = person["electorateAreaKm2"]
        band = next(b for b in ea["house_bands"] if b["max_km2_exclusive"] is None or a < b["max_km2_exclusive"])
        allowance = {"amount": band["amount"], "basis": f"Electorate area {a:,.0f} km² ({band['label']})",
                     "clause": ea["clause"], "areaSource": person.get("electorateAreaSource") or person["aph"]["url"]}
    else:
        allowance = {"amount": None, "basis": "Electorate area not found on Parliament's page", "clause": ea["clause"]}

    total = base + (min_line["amount"] if min_line else 0) + (oh_line["amount"] if oh_line else 0)
    return {
        "_items": [i for i, _ in s11],
        "base": base,
        "ministerial": min_line,
        "officeHolder": oh_line,
        "total": total,
        "atLeast": bool(unconfirmed),
        "unconfirmedRoles": unconfirmed,
        "unpaidRoles": nopay,
        "electorateAllowance": allowance,
    }


def match_s11(r, chamber, person, pc, minority, lgp):
    """Return (item, title) for a role in the Tribunal's s 11 table, ('none',) if it carries no pay, or None."""
    exact = {
        "Leader of the Opposition": "1", "President of the Senate": "2", "Speaker of the House of Representatives": "3",
        "Deputy Leader of the Opposition": "4", "Leader of the Opposition in the Senate": "5",
        "Manager of Opposition Business": "9", "Manager of Opposition Business in the House": "9",
        "Chief Government Whip in the House of Representatives": "10",
        "Manager of Opposition Business in the Senate": "11", "Opposition Chief Whip": "12",
        "Chief Opposition Whip in the House of Representatives": "12",
        "Deputy President of the Senate": "13", "Deputy Speaker": "14",
        "Deputy Leader of the Opposition in the Senate": "15", "Chief Government Whip in the Senate": "16",
        "Chief Opposition Whip in the Senate": "17", "Second Deputy Speaker": "18",
        "Government Whip in the House of Representatives": "19", "Opposition Whip": "20",
        "Government Deputy Whip in the Senate": "24", "Opposition Deputy Whip in the Senate": "25",
        "Opposition Deputy Whip in the House of Representatives": "27", "Opposition Deputy Whip": "27",
        "Member of the Speaker's Panel": "28", "Temporary Chair of Committees": "29",
    }
    if r in exact:
        return (exact[r], r)
    if r == "Chair of Committees":  # same office as Deputy President of the Senate (item 13), counted once
        return ("none",)
    if r == "Chief Government Whip":
        return ("16" if chamber == "senate" else "10", r)
    if r == "Government Whip":
        return ("19", r) if chamber == "house" else None
    if re.match(r"^Independent( ACT| VIC| NSW| QLD| WA| SA| TAS| NT)? Whip", r):
        return ("none",)  # independents are not a party, so no party-whip salary
    if re.match(r"^Leader of (the Australian Greens|One Nation)$", r):
        if not minority:
            return None
        return ("7" if pc["total"] > 10 else "8", r)
    if r in ("Manager of Australian Greens Business in the Senate", "Manager of Greens Business in the Senate"):
        return ("21", r) if (minority and pc["senate"] >= 10) else ("none",)
    m = re.match(r"^(Australian Greens|One Nation|United Australia Party|Australia's Voice|Jacqui Lambie Network|Independent ACT|Independent VIC|Independent)( Whip| Whip in the Senate|.*Whip.*)$", r)
    if m and "Nationals" not in r:
        if minority and chamber == "senate" and pc["senate"] >= 5:
            return ("23", r)
        if not minority:
            return ("none",)  # a party with fewer than 5 members is not a minority party, so no whip salary
        return None
    if r.startswith("Leader of the Jacqui Lambie Network"):
        return ("none",)
    cm = re.match(r"^(Chair|Deputy Chair) of (.+)$", r)
    if cm:
        dep = cm.group(1) == "Deputy Chair"
        c = cm.group(2)
        pick = lambda chair, deputy: (deputy if dep else chair)  # noqa: E731
        if re.search(r"Parliamentary Library", c):
            return ("none",)
        if re.search(r"Broadcasting of Parliamentary Proceedings|Publications|Selection of Bills|Appropriations", c):
            return None  # committees about Parliament's own running: pay rule not confirmed
        if re.search(r"Public Accounts and Audit", c):
            return (pick("31", "46"), r)
        if re.search(r"Public Works", c):
            return (pick("32", "47"), r)
        if re.fullmatch(r"Joint Standing Committee on Foreign Affairs(,| and) (Defence and )?Trade", c):
            return (pick("33", "48"), r)
        if re.search(r"Joint Standing Committee on Treaties", c):
            return (pick("34", "49"), r)
        if re.search(r"Joint Standing Committee on Electoral Matters", c):
            return (pick("35", "50"), r)
        if re.search(r"Select Committee", c):
            return (pick("39", "53"), r)
        if re.search(r"^(Joint Standing Committee|Parliamentary Joint Committee|Joint Committee|Joint Statutory Committee)", c):
            return (pick("36", "51"), r)
        lg = re.match(r"^(.+) (Legislation|References) Committee$", c)
        if lg and lg.group(1) in lgp:
            return ("none",) if dep else ("37", r)
        if chamber == "senate":
            if re.search(r"Privileges", c):
                return (pick("41", "55"), r)
            if re.search(r"Delegated Legislation", c):
                return (pick("43", "57"), r)
            if re.search(r"Scrutiny of Bills", c):
                return (pick("44", "58"), r)
            if re.search(r"Senators' Interests", c):
                return ("none",) if dep else ("60", r)
            return None
        # House
        if re.search(r"Privileges and Members' Interests", c):
            return (pick("42", "56"), r)
        if re.search(r"Standing Committee on Procedure", c):
            return (pick("45", "59"), r)
        if re.search(r"Petitions|Publications|Appropriations and Administration|Selection", c):
            return None
        if re.match(r"^Standing Committee on ", c):
            return (pick("38", "52"), r)
        return None
    return None


# ---------------------------------------------------------------- super
def returned_year(service: list[str]):
    """Year a member came back after a break: the first year after the one in which they left."""
    t = federal_service(service)
    m = re.search(r"Defeated|Retired|Did not contest|Resigned(?! [\d.]+ to contest)", t)
    if not m:
        return None
    years = [int(y) for y in re.findall(r"\b(19\d\d|20\d\d)\b", t[m.start():])]
    return years[1] if len(years) > 1 else None


def joined_before(service: list[str], year: int, cutoff: str) -> bool:
    """True if federal service began before the cutoff date (YYYY-MM-DD).

    Only the cutoff year is unclear from a year alone: then a written date before the cutoff
    (e.g. a by-election) counts; a plain 'Elected ... 2001' means the general election, which
    was on the cutoff day itself (10 November 2001), so it does not."""
    cy, cm, cd = (int(x) for x in cutoff.split("-"))
    if year != cy:
        return year < cy
    for d, mth, y in re.findall(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b", federal_service(service)):
        if int(y) == cy and (int(mth), int(d)) < (cm, cd):
            return True
    return False


def lump_sum_now(pension, born, rule, today):
    """Largest lump sum if they retired today: up to half the pension x a factor of 10, less 1/24 for each whole month over 65 (Handbook paras 59-60)."""
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", born or "")
    if not m:
        return None
    d, mo, y = (int(x) for x in m.groups())
    months = (today.year - y) * 12 + (today.month - mo) - (1 if today.day < d else 0)
    over = max(0, months - 65 * 12)
    factor = max(0.0, rule["factor_to_65"] - over / 24)
    return {"amount": round(pension * rule["max_share_pct"] / 100 * factor), "factor": round(factor, 3), "age": months // 12}


def super_info(person, srules, base, today=None):
    """Which parliamentary super scheme covers this person, and what it gives them, from the rules in config/super_rules.json."""
    today = today or date.today()
    service = person["service"]
    year = first_elected(service)
    year_src = "aph"
    ov = person.get("_override") or {}
    if year is None and ov.get("firstElected"):
        year, year_src = ov["firstElected"], ov["source"]
    out = {"scheme": None, "firstElected": year, "firstElectedSource": year_src}
    pay = person["pay"]
    psa_rate = srules["psa2004"]["rate_pct"]
    psa = {"ratePct": psa_rate, "salary": pay["total"], "amount": round(pay["total"] * psa_rate / 100), "atLeast": bool(pay.get("atLeast"))}
    if year is None:
        out["text"] = "We couldn't find the year they were first elected on Parliament's page, so we can't say which super scheme covers them."
        return out
    closed = srules["pcss"]["closed"]
    if not joined_before(service, year, closed):
        out.update(scheme="PSA2004", psa=psa)
        return out
    if has_break(service):
        out.update(scheme="BOTH", returned=returned_year(service), psa=psa)
        return out
    pc = srules["pcss"]
    sup_salary = base - pc["excluded_portion_of_base"]["amount"]
    served = today.year - year - 1  # completed years, counted low on purpose; exact dates only matter below 18 years
    pr = pc["pension_pct"]
    if served >= pr["max_at_years"]:
        pct = pr["max"]
    else:
        pct = None  # not needed for anyone sitting now; avoid guessing part-years
    contrib = pc["member_contribution_pct"]["after_18_years"] if served >= 18 else pc["member_contribution_pct"]["first_18_years"]
    out.update(scheme="PCSS", pcss={
        "superSalary": sup_salary,
        "pensionPct": pct,
        "pension": round(sup_salary * pct / 100) if pct else None,
        "yearsAtLeast": served,
        "anyAge": joined_before(service, year, pc["any_age_if_joined_before"]["date"]),
        "contributionPct": contrib,
        "contribution": round(sup_salary * contrib / 100),
        "lumpSumNow": lump_sum_now(sup_salary * pct / 100, person.get("born"), pc["lump_sum"], today) if pct else None,
        "holdsPaidOffice": bool(pay.get("ministerial") or pay.get("officeHolder")),
    })
    return out


# ---------------------------------------------------------------- votes
def build_votes(people):
    cfg = load_config("issues.json")
    by_chamber = {"house": [p for p in people if p["chamber"] == "house"],
                  "senate": [p for p in people if p["chamber"] == "senate"]}
    tv_map: dict[str, str] = {}
    unmatched_tv = set()

    def match_tv(url):
        if url in tv_map:
            return tv_map[url]
        parts = url.strip("/").split("/")
        ch, place, nm = parts[1], parts[2], parts[-1].split("_")
        first, last = nm[0], nm[-1]
        cands = [p for p in people if norm(p["name"]).endswith(norm(last)) and first_ok(p["name"].split()[0], first)]
        if len(cands) > 1:
            cands = [p for p in cands if norm(p["electorate"] or "") == norm(place) or norm(p["stateFull"]) == norm(place) or norm(p["state"]) == norm(place)] or cands
        slug = cands[0]["slug"] if len(cands) == 1 else None
        tv_map[url] = slug
        if not slug:
            unmatched_tv.add(url)
        return slug

    issues_out = []
    person_votes: dict[str, dict] = defaultdict(dict)
    for iss in cfg["issues"]:
        out = {k: iss[k] for k in ("id", "short", "topic", "plain", "bill", "aph")}
        out["aphUrl"] = f"{APH}/Parliamentary_Business/Bills_Legislation/Bills_Search_Results/Result?bId={iss['aph']}"
        for ch in ("house", "senate"):
            spec = iss[ch]
            divs = []
            for dv in spec["divisions"]:
                ev = load_evidence("tvfy", dv["id"].replace("/", "_"))
                d = ev["data"]
                counts = Counter(v[2] for v in d["votes"])
                divs.append({
                    "id": dv["id"], "stage": dv["stage"], "checked": dv["checked"],
                    "url": f"{TVFY}/divisions/{dv['id']}", "debate": d.get("oa"), "hansard": d.get("hansard"),
                    "when": d.get("when"), "outcome": d.get("outcome"), "question": dv.get("question") or d.get("question"),
                    "yes": counts.get("Yes", 0), "no": counts.get("No", 0), "absent": counts.get("Absent", 0),
                    "fetched": ev["fetched"][:10],
                })
                for url, nm, vote in d["votes"]:
                    if not url:
                        continue
                    slug = match_tv(url)
                    if slug:
                        person_votes[slug][iss["id"]] = {"chamber": ch, "vote": vote, "division": dv["id"]}
            out[ch] = {"divisions": divs, "note": spec.get("note")}
        issues_out.append(out)
    for p in people:
        pv = person_votes.get(p["slug"], {})
        p["votes"] = {}
        for iss in issues_out:
            v = pv.get(iss["id"])
            own = iss[p["chamber"]]["divisions"]
            if v:
                p["votes"][iss["id"]] = v
            elif own:
                p["votes"][iss["id"]] = {"chamber": p["chamber"], "vote": "Not in Parliament", "division": own[0]["id"]}
            else:
                p["votes"][iss["id"]] = {"chamber": p["chamber"], "vote": "No recorded vote"}
    return issues_out, cfg.get("pending", []), sorted(unmatched_tv)


# ---------------------------------------------------------------- expenses
def build_expenses(people):
    quarters = list_evidence("ipea")[-4:]
    loaded = [(q, load_evidence("ipea", q)) for q in quarters]
    unmatched_offices = []
    for p in people:
        p["expenses"] = {"quarters": []}
    for q, ev in loaded:
        d = ev["data"]
        for code, of in d["offices"].items():
            last, first = of.get("surname") or "", of.get("first") or ""
            cands = [p for p in people if norm(p["name"]).endswith(norm(last).replace(" ", "")) and first_ok(p["name"].split()[0], first)]
            if len(cands) > 1:
                cands = [p for p in cands if norm(p["electorate"] or "") == norm(of.get("electorate") or "")] or cands
            if len(cands) != 1:
                unmatched_offices.append(f"{q}: {of.get('name')}")
                continue
            p = cands[0]
            rep = (d.get("repayments") or {}).get("byOffice", {}).get(code, 0)
            p["expenses"]["office"] = code
            p["expenses"]["quarters"].append({
                "q": d["quarter"], "total": of["total"], "cats": of["cats"], "repaid": round(rep, 2),
            })
    for p in people:
        qs = sorted(p["expenses"]["quarters"], key=lambda x: x["q"])
        p["expenses"]["quarters"] = qs
        p["expenses"]["last12"] = round(sum(x["total"] for x in qs), 2) if len(qs) == 4 else None
    files = {ev["data"]["quarter"]: {"file": ev["data"]["file"], "dataset": ev["data"]["dataset"],
                                     "fetched": ev["fetched"][:10], "label": ev["data"].get("title", "")}
             for _, ev in loaded}
    return files, unmatched_offices


# ---------------------------------------------------------------- interests
INTEREST_CATS = [
    # key, heading, one, many
    ("realEstate", "Property", "property", "properties"),
    ("shareHoldings", "Shares", "shareholding", "shareholdings"),
    ("trusts", "Trusts", "trust", "trusts"),
    ("registeredDirectorshipsOfCompanies", "Company directorships", "directorship", "directorships"),
    ("partnerships", "Partnerships", "partnership", "partnerships"),
    ("investments", "Investments", "investment", "investments"),
    ("liabilities", "Loans and debts", "loan or debt", "loans and debts"),
    ("savingsOrInvestmentAccounts", "Bank and investment accounts", "account", "accounts"),
    ("otherAssets", "Other assets", "other asset", "other assets"),
    ("otherIncome", "Other income", "income source", "income sources"),
    ("gifts", "Gifts", "gift", "gifts"),
    ("sponsoredTravelOrHospitality", "Sponsored travel and hospitality", "trip or hospitality", "trips and hospitality"),
    ("memberships", "Memberships", "membership", "memberships"),
    ("officeHolderDonating", "Groups they hold office in or donate to", "group", "groups"),
    ("otherInterest", "Other interests", "other interest", "other interests"),
]
NA_TEXT = re.compile(r"^\s*(not\s*applicable|nil\s*applicable|n/?a|nil|none|no|[-–.]+|none other than (as )?otherwise disclosed.*)\s*\.?\s*$", re.I)
ALL_OF = re.compile(r"^\s*all (spouse|partner|spouse\s*/\s*partner|dependent|dependant|children)\b", re.I)


def _nrm(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


STOP = {"in", "the", "of", "and", "a", "an", "held", "by", "at", "for", "to", "with", "via", "on", "-", "—"}


def _toks(t):
    return {w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if w not in STOP}


def _dmy(d):
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", d or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None


def _glance(entries_by_cat, changes_by_cat):
    """entries: [{t, who}] as first declared; changes: [{type, t, who, date, unsure}] in date order.
    Each removal crosses out the matching entry if there is one; otherwise it is listed as removed."""
    cats = []
    for key, label, one, many in INTEREST_CATS:
        ents = [dict(e, src="statement") for e in entries_by_cat.get(key, [])]
        for c in sorted(changes_by_cat.get(key, []), key=lambda c: c.get("date") or ""):
            extra = {k: c[k] for k in ("page",) if c.get(k)}
            if c["type"] == "add":
                ents.append({"t": c["t"], "who": c.get("who"), "src": "added", "date": c.get("date"), "unsure": c.get("unsure", False), **extra})
            else:
                n = _nrm(c["t"])
                m_all = ALL_OF.match(c["t"])
                if m_all:
                    whom = "children" if m_all.group(1).lower().startswith(("dep", "child")) else "partner"
                    hits = [e for e in ents if not e.get("removed") and e.get("who") == whom]
                    for e in hits:
                        e["removed"] = c.get("date") or "date not given"
                    if hits:
                        continue
                first = lambda e: _nrm(e["t"].split(" — ")[0])
                hit = next((e for e in ents if not e.get("removed") and not e.get("crossed") and n and (n in _nrm(e["t"]) or _nrm(e["t"]) in n)
                            and (c.get("who") in (None, e.get("who")))), None)
                hit = hit or next((e for e in ents if not e.get("removed") and len(first(e)) >= 8 and first(e) in n
                                   and (c.get("who") in (None, e.get("who")))), None)
                if not hit:
                    # same words in a different order ("Nanango — Residential block (Held in Young Family Trust)"
                    # vs "Residential block in Nanango (Young Family Trust) July 2025"): best match if nearly
                    # every word of the entry is in the removal
                    rt = _toks(c["t"])
                    best = max(((len(_toks(e["t"]) & rt) / len(_toks(e["t"])), i) for i, e in enumerate(ents)
                                if not e.get("removed") and e["src"] != "removal" and len(_toks(e["t"])) >= 2
                                and c.get("who") in (None, e.get("who"))), default=(0, None))
                    if best[0] >= 0.75:
                        hit = ents[best[1]]
                if hit:
                    hit["removed"] = c.get("date") or "date not given"
                else:
                    ents.append({"t": c["t"], "who": c.get("who"), "src": "removal", "removed": c.get("date") or "date not given",
                                 "unsure": c.get("unsure", False), **extra,
                                 **({"withStatement": True} if c.get("withStatement") else {})})
        if ents:
            def live(who):
                kept = sum(1 for e in ents if e.get("who") == who and e["src"] != "removal" and not e.get("removed")
                           and not e.get("crossed"))
                # a removal lodged with the statement itself is already left out of the statement's list
                gone = sum(1 for e in ents if e.get("who") == who and e["src"] == "removal" and not e.get("withStatement"))
                return max(0, kept - gone)
            whos = {e.get("who") for e in ents}
            main = live(None) if None in whos else live("self")
            others = sorted(w for w in whos if w not in (None, "self") and live(w))
            cats.append({"key": key, "label": label, "one": one, "many": many, "count": main, "others": others, "entries": ents})
    return cats


def _senate_glance(st):
    entries, changes = {}, {}
    for key, *_ in INTEREST_CATS:
        block = st.get(key) or {}
        for it in block.get("interests", []):
            vals = [str(v).strip() for k, v in it.items() if k not in ("id", "type") and v and str(v).strip()]
            if not vals or all(NA_TEXT.match(v) for v in vals):
                continue
            t = " — ".join(v for v in vals if not NA_TEXT.match(v))
            if key == "trusts" and it.get("type") == "trustee":
                t += " (as trustee)"
            entries.setdefault(key, []).append({"t": t, "who": None})
        for a in block.get("alterations", []):
            if not a.get("details") or NA_TEXT.match(a["details"]):
                continue
            changes.setdefault(key, []).append({"type": "add" if a.get("alterationType") == "Addition" else "remove",
                                                "t": a["details"].strip(), "who": None, "date": (a.get("createdOn") or "")[:10] or None})
    return _glance(entries, changes)


def _house_glance(hs):
    entries, changes = {}, {}
    for sec, block in hs.get("sections", {}).items():
        key = block["key"]
        for it in block["items"]:
            vals = [v for _, v in it["fields"] if v and not NA_TEXT.match(v)]
            if not vals:
                continue
            t = " — ".join(vals)
            if sec == "2ii":
                t += " (as trustee)"
            e = {"t": t, "who": it["who"], "asWritten": not it.get("paired", True)}
            for k in ("crossed", "hand", "page"):
                if it.get(k):
                    e[k] = it[k]
            entries.setdefault(key, []).append(e)
    for a in hs.get("alterations", []):
        c = {"type": a["type"], "t": a["details"], "who": a["who"],
             "date": _dmy(a.get("submitted")) or _dmy(a.get("processed")), "unsure": not a.get("paired", True)}
        for k in ("page", "withStatement"):
            if a.get(k):
                c[k] = a[k]
        changes.setdefault(a["key"], []).append(c)
    return _glance(entries, changes)


# Three House members lodge their statements as pictures (scanned or photographed paper), with no text
# in the file. Those are copied by hand, page by page, into config/transcriptions/ and read twice.
# A copy is tied to the exact file it was copied from (its ?rev= number): when Parliament replaces the
# file, the page says so and check.py warns until the new pages are copied.
SECTION_KEYS = {"1": ("shareHoldings", "Shares"), "2i": ("trusts", "Trusts"), "2ii": ("trusts", "Trusts (as trustee)"),
                "3": ("realEstate", "Property"), "4": ("registeredDirectorshipsOfCompanies", "Company directorships"),
                "5": ("partnerships", "Partnerships"), "6": ("liabilities", "Loans and debts"), "7": ("investments", "Investments"),
                "8": ("savingsOrInvestmentAccounts", "Bank and investment accounts"), "9": ("otherAssets", "Other assets"),
                "10": ("otherIncome", "Other income"), "11": ("gifts", "Gifts"),
                "12": ("sponsoredTravelOrHospitality", "Sponsored travel and hospitality"), "13": ("memberships", "Memberships"),
                "14": ("otherInterest", "Other interests")}


def _form_id(url):
    """The file a copy belongs to: its path and its ?rev= number (the &hash= part is ignored)."""
    m = re.match(r"([^?]+)(?:\?.*?\brev=([0-9a-f]+))?", url or "", re.I)
    return (m.group(1).lower(), (m.group(2) or "").lower()) if m else ("", "")


def load_transcriptions():
    out = {}
    folder = Path(__file__).resolve().parent.parent / "config" / "transcriptions"
    for f in sorted(folder.glob("*.json")):
        t = _json.loads(f.read_text(encoding="utf-8"))
        sections = {}
        for sec, items in t["sections"].items():
            key, label = SECTION_KEYS[sec]
            sections[sec] = {"key": key, "label": label, "items": [dict(it, paired=True) for it in items]}
        alts = []
        for a in t["alterations"]:
            sec = re.match(r"\s*(\d+)", a["item"]).group(1)
            alts.append({"type": a["type"], "item": a["item"], "key": SECTION_KEYS[sec][0], "who": a["who"],
                         "details": a["details"], "submitted": a["date"], "processed": None, "paired": True, "page": a["page"],
                         "withStatement": a.get("withStatement", False)})
        t["_hs"] = {"sections": sections, "alterations": alts}
        t["_file"] = f"config/transcriptions/{f.name}"
        out[_form_id(t["source"])[0]] = t
    return out


def _counts(cats):
    """For the at-a-glance line: how many the member holds now (their own entries; senators' lists don't
    say whose), and whether a partner or children have entries too."""
    return [[c["label"], c["count"], c["one"], c["many"], c["others"]] for c in cats if c["count"] or c["others"]]


def build_interests(people):
    reg = load_evidence("registers", "interests")
    st = load_evidence("registers", "senate_statements")
    try:
        hs_all = load_evidence("registers", "house_statements")["data"]["statements"]
    except FileNotFoundError:
        hs_all = {}
    checked = reg["fetched"][:10]
    statements = st["data"]["statements"]
    house_rows = reg["data"]["house"]
    transcriptions = load_transcriptions()
    missing = []
    for p in people:
        if p["chamber"] == "senate":
            s = statements.get(p["mpid"]) or statements.get(p["mpid"].lower()) or statements.get(p["mpid"].upper())
            row = next((r for r in reg["data"]["senate"] if r["url"].lower().endswith("/" + p["mpid"].lower())), None)
            if s and row:
                cats = _senate_glance(s)
                p["interests"] = {"url": row["url"], "updated": row["updated"][:10], "checked": checked, "kind": "senate",
                                  "file": f"data/interests/{p['slug']}.json", "counts": _counts(cats)}
                write_json(PUBLIC_OUT / "data" / "interests" / f"{p['slug']}.json",
                           {"name": p["name"], "source": row["url"], "checked": checked, "kind": "senate",
                            "how": "Parliament's Senate register data, word for word.", "cats": cats})
            else:
                p["interests"] = None
                missing.append(p["name"])
        else:
            row = next((r for r in house_rows if f"/members/{p['mpid']}/".lower() in r["url"].lower()), None)
            if not row:
                last = norm(p["name"].split()[-1])
                cands = [r for r in house_rows if norm(r["name"].split(",")[0]) == last and norm(p["electorate"]) in norm(r["name"])]
                cands = [r for r in cands if first_ok(r["name"].split(",")[1].split()[-1], p["name"].split()[0])] or cands
                row = cands[0] if len(cands) == 1 else None
            if not row:
                p["interests"] = None
                missing.append(p["name"])
                continue
            hs = hs_all.get(row["url"])
            base = {"url": row["url"], "updated": row["updated"], "checked": checked}
            tr = transcriptions.get(_form_id(row["url"])[0])
            if tr and (not hs or hs.get("scanned")):
                same = _form_id(tr["source"]) == _form_id(row["url"])
                cats = _house_glance(tr["_hs"])
                info = {"copied": tr["transcribed"], "pages": tr["pages"], "how": tr["how"], "checked": tr["checked"],
                        "notes": tr.get("notes", []), "copiedFrom": tr["source"], "formChanged": not same,
                        "copyFile": tr["_file"]}
                p["interests"] = {**base, "kind": "house-transcribed", "file": f"data/interests/{p['slug']}.json",
                                  "counts": _counts(cats), "read": tr["transcribed"], "formChanged": not same}
                write_json(PUBLIC_OUT / "data" / "interests" / f"{p['slug']}.json",
                           {"name": p["name"], "source": row["url"], "checked": checked, "read": tr["transcribed"],
                            "kind": "house-transcribed",
                            "how": "Parliament published this statement as pictures of paper pages, not text. We copied it by hand, word for word, and checked every word twice.",
                            "cats": cats, "transcription": info, "warnings": []})
                continue
            if hs and not hs.get("scanned") and not hs.get("error"):
                cats = _house_glance(hs)
                p["interests"] = {**base, "kind": "house", "file": f"data/interests/{p['slug']}.json", "counts": _counts(cats),
                                  "read": hs.get("fetched", "")[:10]}
                write_json(PUBLIC_OUT / "data" / "interests" / f"{p['slug']}.json",
                           {"name": p["name"], "source": row["url"], "checked": checked, "read": hs.get("fetched", "")[:10],
                            "kind": "house", "how": "Read word for word from the member's statement on Parliament's register.",
                            "cats": cats, "warnings": hs.get("warnings", [])})
            else:
                p["interests"] = {**base, "kind": "house-scanned" if (hs or {}).get("scanned") else "house-pdf"}
    return missing


# ---------------------------------------------------------------- photos
def attach_photos(people):
    have = {p.stem for p in (PUBLIC_OUT / "portraits").glob("*.jpg")}
    for p in people:
        p["photo"] = f"portraits/{p['slug']}.jpg" if p["slug"] in have else None


def diff_sites(old, new):
    """Plain-English list of what changed since the last build (for the public change log)."""
    out = []
    o = {p["mpid"]: p for p in old.get("people", [])}
    n = {p["mpid"]: p for p in new["people"]}
    for k in n.keys() - o.keys():
        out.append(f"{n[k]['name']} joined ({n[k]['party']}, {n[k]['electorate'] or n[k]['stateFull']}).")
    for k in o.keys() - n.keys():
        out.append(f"{o[k]['name']} is no longer listed by Parliament.")
    for k in n.keys() & o.keys():
        a, b = o[k], n[k]
        if a.get("party") != b.get("party"):
            out.append(f"{b['name']}: party changed from {a.get('party')} to {b['party']}.")
        added = set(b.get("roles", [])) - set(a.get("roles", []))
        gone = set(a.get("roles", [])) - set(b.get("roles", []))
        if added:
            out.append(f"{b['name']}: new role(s) - {'; '.join(sorted(added))}.")
        if gone:
            out.append(f"{b['name']}: role(s) ended - {'; '.join(sorted(gone))}.")
        pa, pb = (a.get("pay") or {}).get("total"), b["pay"]["total"]
        if pa is not None and pa != pb:
            out.append(f"{b['name']}: pay changed from ${pa:,} to ${pb:,}.")
    oq, nq = set((old.get("meta") or {}).get("quarters", {})), set(new["meta"]["quarters"])
    for q in sorted(nq - oq):
        out.append(f"New IPEA spending data added: {q}.")
    od = {d["id"] for i in old.get("issues", []) for ch in ("house", "senate") for d in i[ch]["divisions"]}
    for i in new["issues"]:
        for ch in ("house", "senate"):
            for d in i[ch]["divisions"]:
                if d["id"] not in od:
                    out.append(f"New vote added: {i['short']} ({'House' if ch == 'house' else 'Senate'}, {d['when'][:16]}).")
    return out


def main():
    rules = load_config("pay_rules.json")
    srules = load_config("super_rules.json")
    people_overrides = {k: v for k, v in load_config("people_overrides.json").items() if not k.startswith("_")}
    people, members_checked = build_people()
    party_counts: dict = defaultdict(lambda: {"total": 0, "senate": 0, "house": 0})
    for p in people:
        party_counts[p["partyFull"]]["total"] += 1
        party_counts[p["partyFull"]][p["chamber"]] += 1
    SINGLE = {"1", "2", "3", "4", "5", "6", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18"}
    claims = Counter()
    for p in people:
        for i in compute_pay(p, rules, party_counts)["_items"]:
            claims[i] += 1
    conflicted = frozenset(i for i in SINGLE if claims[i] > 1)
    overrides = {k: v for k, v in rules.get("electorate_area_overrides", {}).items() if not k.startswith("_")}
    for p in people:
        if p["chamber"] == "house" and p["electorateAreaKm2"] is None and p["electorate"] in overrides:
            p["electorateAreaKm2"] = overrides[p["electorate"]]["km2"]
            p["electorateAreaSource"] = overrides[p["electorate"]]["source"]
        p["pay"] = compute_pay(p, rules, party_counts, conflicted)
        p["pay"].pop("_items", None)
        p["_override"] = people_overrides.get(p["mpid"])
        p["super"] = super_info(p, srules, rules["base_salary"]["amount"])
        p.pop("_override", None)
    print("single offices claimed by more than one person (left unconfirmed):", sorted(conflicted))
    issues, pending, unmatched_tv = build_votes(people)
    quarters, unmatched_offices = build_expenses(people)
    missing_interests = build_interests(people)
    attach_photos(people)
    for p in people:
        for k in ("ministerialCurrent", "partyPositionsCurrent"):
            p.pop(k, None)
    site = {
        "meta": {
            "built": now_iso(),
            "membersChecked": members_checked,
            "counts": {"total": len(people), "house": sum(p["chamber"] == "house" for p in people),
                       "senate": sum(p["chamber"] == "senate" for p in people)},
            "quarters": quarters,
            "ipeaPage": "https://www.ipea.gov.au/reporting/expenditure",
            "pay": {"base": rules["base_salary"]["amount"], "sources": rules["sources"]},
            "super": srules,
            "sources": [
                {"id": "aph", "label": "Parliament of Australia - members, roles, electorate area", "url": APH + "/Senators_and_Members"},
                {"id": "votes", "label": "They Vote For You (OpenAustralia Foundation) - recorded votes, built from Hansard", "url": TVFY},
                {"id": "ipea", "label": "IPEA expenses data on data.gov.au (CC BY 3.0 AU)", "url": "https://data.gov.au/data/organization/ipea"},
                {"id": "remt", "label": rules["sources"]["determination"]["label"], "url": rules["sources"]["determination"]["url"]},
                {"id": "min", "label": rules["sources"]["ministerial"]["label"], "url": rules["sources"]["ministerial"]["url"]},
                {"id": "reg-h", "label": "Register of Members' Interests", "url": APH + "/Senators_and_Members/Members/Register"},
                {"id": "reg-s", "label": "Register of Senators' Interests", "url": APH + "/Parliamentary_Business/Committees/Senate/Senators_Interests/Senators_Interests_Register"},
            ],
        },
        "issues": issues,
        "pending": pending,
        "people": sorted(people, key=lambda p: norm(p["name"].split()[-1]) + norm(p["name"])),
    }
    import json as _json
    old_path = DATA_OUT / "site.json"
    old = _json.loads(old_path.read_text(encoding="utf-8")) if old_path.exists() else None
    changes = diff_sites(old, site) if old else []
    site["meta"]["changes"] = changes
    log_path = PUBLIC_OUT / "data" / "changelog.json"
    log = _json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else []
    if changes:
        log.insert(0, {"date": site["meta"]["built"][:10], "changes": changes})
        write_json(log_path, log[:104])
    elif not log_path.exists():
        write_json(log_path, [])
    old_path.write_text(_json.dumps(site, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    report = {"unmatchedVotePeople": unmatched_tv, "unmatchedExpenseOffices": unmatched_offices,
              "missingInterests": missing_interests}
    write_json(Path(__file__).resolve().parent.parent / "build-report.json", report)
    print(f"built {len(people)} people, {len(issues)} issues; unmatched TVFY {len(unmatched_tv)}, "
          f"unmatched IPEA offices {len(unmatched_offices)}, missing interests {len(missing_interests)}")


if __name__ == "__main__":
    main()
