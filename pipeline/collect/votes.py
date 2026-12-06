"""Collector: how every member actually voted on the watch-list bills.

Sources
  * They Vote For You division pages (built by the OpenAustralia Foundation from
    Parliament's own Hansard): every member's Aye / No / Absent, the bill links,
    and the link to the Hansard debate.
  * The OpenAustralia debate page for that division: the exact question the
    chamber was asked ("that the remaining stages be agreed to and the bills be
    now passed", "that this bill be now read a third time", ...). We match it by
    the division's clock time, so the site can quote the question being voted on.

The watch list lives in config/issues.json. Which division counts for each bill is
a human decision made once and written there; everything else is fetched.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import fetch, load_config, save_evidence  # noqa: E402

TVFY = "https://theyvoteforyou.org.au/divisions/"


def _t(el) -> str:
    return re.sub(r"\s+", " ", el.get_text(" ")).strip() if el else ""


def parse_division(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    main = _t(soup.find("main")) or _t(soup.body)
    links = [(_t(a), a.get("href") or "") for a in soup.find_all("a")]
    votes = []
    for row in soup.select("tr.member-row"):
        a = row.select_one('a[href*="/people/"]')
        cell = row.select_one("td.cell-vote")
        votes.append([a.get("href") if a else None, _t(a), _t(cell)])
    m_summary = re.search(r"Summary (.{0,700}?) (Votes|Amendment text)", main)
    return {
        "title": _t(soup.find("h1")),
        "when": (re.search(r"\d+\w\w \w+ \d{4}, \d+:\d\d [AP]M", main) or [""])[0],
        "outcome": (re.search(r"(Passed|Not passed) by an? \w+ majority", main) or [""])[0],
        "summary": m_summary.group(1) if m_summary else (
            "(not yet summarised)" if "yet to be summarised" in main else ""),
        "bills": [[t, h] for t, h in links if "billhome" in h],
        "oa": next((h for t, h in links if "openaustralia" in h), None),
        "hansard": next((h for t, h in links if t == "Hansard source"), None),
        "votes": votes,
    }


def question_at(oa_html: str, clock: str) -> str | None:
    """Return the question the chamber was asked at the division's clock time.

    The debate page prints a time stamp before each speech; the chair states the
    question in the speech given at the minute the division was called. We take
    the last 'The question is ...' sentence in the speech stamped with that time,
    or failing that the last one before the next time stamp after it.
    """
    soup = BeautifulSoup(oa_html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    lines = [re.sub(r"\s+", " ", s).strip() for s in soup.stripped_strings]
    want = clock.upper()
    stamp, best, segment = None, None, []

    def take(st, seg):
        qs = re.findall(r"The question (?:before the (?:House|Senate) )?(?:now )?is[^.]{0,300}\.", " ".join(seg))
        return qs[-1] if (st == want and qs) else None

    for s in lines:
        if re.fullmatch(r"\d{1,2}:\d\d [ap]m", s, flags=re.I):  # the site prints times in lower case
            best = take(stamp, segment) or best
            stamp, segment = s.upper(), []
        else:
            segment.append(s)
    best = take(stamp, segment) or best
    return best


def collect() -> None:
    issues = load_config("issues.json")["issues"]
    for issue in issues:
        for chamber in ("house", "senate"):
            for div in issue.get(chamber, {}).get("divisions", []):
                path = div["id"]
                d = parse_division(fetch(TVFY + path))
                clock = (re.search(r"\d+:\d\d [AP]M", d["when"]) or [None])[0]
                d["question"] = None
                if d["oa"] and clock:
                    try:
                        d["question"] = question_at(fetch(d["oa"]), clock)
                    except RuntimeError:
                        d["question"] = None
                save_evidence("tvfy", path.replace("/", "_"), d, meta={"source": TVFY + path})
                print("vote:", path, len(d["votes"]), "votes;", d["question"])


if __name__ == "__main__":
    collect()
