"""Collector: the registers of interests (what MPs and senators must declare).

House of Representatives
  Register page lists every member, the date their statement was last updated,
  and a link to their statement (a PDF). We keep the link and the date.
  https://www.aph.gov.au/Senators_and_Members/Members/Register

Senate
  The Senate's register runs on a public data service that the register page
  itself reads. It returns each senator's statement as structured data (real
  estate, shares, trusts, gifts ... and every alteration with its date), so
  senators' interests are shown exactly as lodged, with no retyping.
  https://www.aph.gov.au/Parliamentary_Business/Committees/Senate/Senators_Interests/Senators_Interests_Register
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import fetch, save_evidence  # noqa: E402

HOUSE_REGISTER = "https://www.aph.gov.au/Senators_and_Members/Members/Register"
SENATE_REGISTER = "https://www.aph.gov.au/Parliamentary_Business/Committees/Senate/Senators_Interests/Senators_Interests_Register"
SENATE_ENV = "https://www.aph.gov.au/js/apps/senators-interests-register/build/env.js"


def parse_house(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        a = tr.find("a")
        if len(tds) >= 2 and a:
            rows.append({
                "updated": re.sub(r"\s+", " ", tds[0].get_text(" ")).strip(),
                "name": re.sub(r"\s+", " ", tds[1].get_text(" ")).strip(),
                "url": a.get("href"),
            })
    return rows


def senate_api_base() -> str:
    env = fetch(SENATE_ENV)
    m = re.search(r"SENATORS_API_BASE_URL:\s*'([^']+)'", env)
    if not m:
        raise RuntimeError("Senate register data address not found")
    return m.group(1)


def collect() -> None:
    house = parse_house(fetch(HOUSE_REGISTER))
    base = senate_api_base()
    listing = json.loads(fetch(base + "/queryStatements?currentPage=1&pageSize=200&sortBy=senator&sortDirection=ascending"))
    items = listing["statementOfRegisterableInterests"]
    statements = {}
    for it in items:
        statements[it["cdapId"]] = json.loads(fetch(base + "/getSenatorStatement?cdapId=" + it["cdapId"]))
    senate = [
        {"name": it["name"], "party": it.get("senatorParty"), "state": it.get("state"),
         "updated": it.get("lastDateUpdated"), "cdapId": it["cdapId"],
         "url": SENATE_REGISTER + "/" + it["cdapId"]}
        for it in items
    ]
    save_evidence("registers", "interests", {"house": house, "senate": senate},
                  meta={"house_source": HOUSE_REGISTER, "senate_source": SENATE_REGISTER})
    save_evidence("registers", "senate_statements", {"list": items, "statements": statements},
                  meta={"source": SENATE_REGISTER, "data_service": base})
    print(f"registers: {len(house)} House, {len(senate)} Senate statements")


if __name__ == "__main__":
    collect()
