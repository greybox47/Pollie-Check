"""Collector: what each parliamentarian's office spent, quarter by quarter.

Source: the Independent Parliamentary Expenses Authority (IPEA) datasets on
data.gov.au (Creative Commons Attribution 3.0 Australia). Each quarter has an
'expenses' CSV (every transaction, or IPEA's own aggregated totals) and a
'repayments' CSV. We add up each office's spending by IPEA's own top-level
category, and keep the link to the exact file every number came from.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import fetch, save_evidence  # noqa: E402
import json  # noqa: E402

CKAN = "https://data.gov.au/data/api/3/action/"
QUARTERS_TO_KEEP = 4


def _num(s: str) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return 0.0


def aggregate(expenses_csv: str) -> dict:
    reader = csv.DictReader(io.StringIO(expenses_csv))
    out: dict = {"rows": 0, "total": 0.0, "offices": {}, "quarter": ""}
    for r in reader:
        out["rows"] += 1
        out["quarter"] = r.get("ReportingPeriodId") or out["quarter"]
        code = r["OfficeCode"]
        amt = _num(r.get("Amount"))
        of = out["offices"].setdefault(code, {
            "name": r.get("FullNameWithTitle"), "surname": r.get("Surname"), "first": r.get("FirstName"),
            "electorate": r.get("Electorate"), "state": r.get("StateOrTerritory"), "party": r.get("Party"),
            "total": 0.0, "cats": {},
        })
        of["total"] += amt
        cat = r.get("HighLevelCategory") or "Other"
        of["cats"][cat] = of["cats"].get(cat, 0.0) + amt
        out["total"] += amt
    for of in out["offices"].values():
        of["total"] = round(of["total"], 2)
        of["cats"] = {k: round(v, 2) for k, v in of["cats"].items()}
    return out


def repayments(csv_text: str) -> dict:
    reader = csv.DictReader(io.StringIO(csv_text))
    by: dict = {}
    for r in reader:
        amount_key = next((k for k in r if k and re.search("amount", k, re.I)), None)
        by[r.get("OfficeCode")] = by.get(r.get("OfficeCode"), 0.0) + _num(r.get(amount_key))
    return by


def collect() -> None:
    res = json.loads(fetch(CKAN + "package_search?fq=organization:ipea&rows=60&sort=metadata_created%20desc"))
    packages = [p for p in res["result"]["results"] if "Expenditure" in p["title"]]
    kept = 0
    for p in packages:
        if kept >= QUARTERS_TO_KEEP:
            break
        exp = next((r for r in p["resources"] if re.search("expenses", r["name"], re.I)), None)
        rep = next((r for r in p["resources"] if re.search("repayments", r["name"], re.I)), None)
        if not exp:
            continue
        o = aggregate(fetch(exp["url"]))
        o.update({"dataset": "https://data.gov.au/data/dataset/" + p["name"], "file": exp["url"], "title": p["title"]})
        if rep:
            o["repayments"] = {"file": rep["url"], "byOffice": repayments(fetch(rep["url"]))}
        save_evidence("ipea", o["quarter"], o, meta={"source": o["dataset"]})
        print("ipea:", o["quarter"], o["rows"], "rows", len(o["offices"]), "offices")
        kept += 1


if __name__ == "__main__":
    collect()
