"""Collector: who is in Parliament right now, straight from Parliament's own site.

Source: https://www.aph.gov.au/Senators_and_Members/Parliamentarian_Search_Results
        (House: mem=1, Senate: sen=1; 12 results a page)
and each member's official profile page (Parliamentarian?MPID=...).

From the profile we keep only what the site uses: current positions, parliamentary
service (first elected), current ministerial / parliamentary / party positions,
date of birth line, and electorate name and area (for the electorate allowance band).
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ThreadPoolExecutor

from bs4 import BeautifulSoup

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from common import fetch, save_evidence  # noqa: E402

BASE = "https://www.aph.gov.au"
SEARCH = BASE + "/Senators_and_Members/Parliamentarian_Search_Results?page={page}&q=&{q}&par=-1&gen=0&ps=12&st=1"


def _t(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ")).strip() if el else ""


def _dl_to_dict(dl, skip=("Connect",)) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    key = None
    for el in dl.find_all(["dt", "dd"], recursive=False):
        if el.name == "dt":
            key = _t(el)
            if key not in skip:
                out.setdefault(key, [])
        elif key and key not in skip:
            items = [_t(li) for li in el.find_all("li")]
            out[key] = items or [_t(el)]
    return out


def parse_search_page(html: str, chamber: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    people = []
    for h4 in soup.select("h4.title"):
        row = h4.find_parent(class_="row")
        a = h4.find("a")
        img = row.find("img") if row else None
        dl = row.find("dl") if row else None
        people.append(
            {
                "chamber": chamber,
                "name": _t(a),
                "href": a.get("href"),
                "photo": img.get("src") if img else None,
                "fields": _dl_to_dict(dl) if dl else {},
            }
        )
    return people


def _current(items: list[str]) -> list[str]:
    # "X from 23.5.2022." (no end date) or "Party. Served: 03.05.2025 to present" = current
    return [x for x in items if re.search(r"from [\d.]+\.?$", x) or "to present" in x]


def parse_profile(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    bio_dl = next((dl for dl in soup.find_all("dl") if "Parliamentary service" in dl.get_text()), None)
    bio = _dl_to_dict(bio_dl) if bio_dl else {}
    top_dl = soup.select_one("dl.dl--inline__result")
    return {
        "h1": _t(soup.find("h1")),
        "top": _dl_to_dict(top_dl) if top_dl else {},
        "service": bio.get("Parliamentary service", []),
        "ministerial": _current(bio.get("Ministerial appointments", [])),
        "parl_positions": _current(bio.get("Parliamentary positions", [])),
        "party_positions": _current(bio.get("Parliamentary party positions", [])),
        "personal": [x for x in bio.get("Personal", []) if x.startswith("Born")],
        "electorate": [x for x in bio.get("Electorate", []) if re.match(r"^(Name|Area):", x)],
        "committee_current": len(_current(bio.get("Committee service", []))),
    }


def collect() -> None:
    people: list[dict] = []
    for chamber, q in (("house", "mem=1"), ("senate", "sen=1")):
        for page in range(1, 30):
            items = parse_search_page(fetch(SEARCH.format(page=page, q=q)), chamber)
            if not items:
                break
            people.extend(items)
    hrefs = [p["href"] for p in people]

    def one(href):
        return href, parse_profile(fetch(BASE + href))

    with ThreadPoolExecutor(max_workers=4) as pool:
        profiles = dict(pool.map(one, hrefs))
    save_evidence(
        "aph",
        "members",
        {"list": people, "profiles": profiles},
        meta={"source": SEARCH.format(page=1, q="mem=1"), "profile_base": BASE},
    )
    print(f"aph: {len(people)} members, {len(profiles)} profiles")


if __name__ == "__main__":
    collect()
