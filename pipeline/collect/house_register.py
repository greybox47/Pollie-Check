"""Collector + reader: House of Representatives members' statements of interests.

Since the 48th Parliament, most members' statements are produced by Parliament's
online register as a PDF form with real text in it (not a scan). Every statement
has the same 14 numbered sections, each a table with rows for Self, Spouse/Partner
and Dependent Children, followed by "Notification of alteration(s)" pages with
ADDITION and DELETION tables and the date each notification was submitted.

This module reads those tables cell by cell from the PDF's text layer:
  * a new item inside a cell starts after a paragraph gap (15pt or more between
    lines); a wrapped line inside one item sits 12pt below the line before it;
  * in alteration tables each item's category number ("9. Other Assets") anchors
    the item, and the details are paired with it.
Every word inside a table cell must end up in the output: `coverage` counts them,
and check.py fails a statement where any word was lost.

A few members still lodge a scanned form (no text layer). Those are left as a
link: we don't retype scans.
"""
from __future__ import annotations

import io
import json
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

logging.getLogger("pdfminer").setLevel(logging.ERROR)

SECTIONS = {
    "1": ("shareHoldings", "Shares"),
    "2i": ("trusts", "Trusts"),
    "2ii": ("trusts", "Trusts (as trustee)"),
    "3": ("realEstate", "Property"),
    "4": ("registeredDirectorshipsOfCompanies", "Company directorships"),
    "5": ("partnerships", "Partnerships"),
    "6": ("liabilities", "Loans and debts"),
    "7": ("investments", "Investments"),
    "8": ("savingsOrInvestmentAccounts", "Bank and investment accounts"),
    "9": ("otherAssets", "Other assets"),
    "10": ("otherIncome", "Other income"),
    "11": ("gifts", "Gifts"),
    "12": ("sponsoredTravelOrHospitality", "Sponsored travel and hospitality"),
    "13": ("memberships", "Memberships"),
    "14": ("otherInterest", "Other interests"),
}
HEADER_WORDS = {
    "Name of company", "Name of trust/nominee company", "Nature of its operation", "Beneficial interests",
    "Nature of operation", "Beneficiary of the trust", "Location", "Purpose for which owned", "Activities of company",
    "Name", "Nature of interest", "Activities of partnership", "Nature of liability", "Creditor", "Type of investment",
    "Body in which investment is held", "Nature of account", "Name of bank/institution", "Nature of any other assets",
    "Nature of income", "Detail of gifts", "Details of travel/hospitality", "Name of organisation", "Item", "Details",
}
WHO = {"self": "self", "spouse/partner": "partner", "spouse/ partner": "partner", "dependentchildren": "children"}
NA = re.compile(r"^\s*(not\s*applicable|nil\s*applicable|n/?a|nil|none|no|-+)\s*\.?\s*$", re.I)
NEW_ITEM_GAP = 13.5      # pt between line tops: 15 = new paragraph, 12 = wrapped line of the same paragraph
PARA_STEP = 15.0         # one paragraph step
CELL_PAD = 5.4           # text inset from a cell's edge
SPACE_W = 2.8            # a space in 10pt Arial
BLANK_LINE_GAP = 25.0    # a blank line between two lines: never the same entry
ALT_ITEM_GAP = 20.0      # alteration entries are 30pt+ apart; a typed line break inside one entry is 15pt
SAME_LINE = 2.0


def who_of(text: str) -> str | None:
    k = re.sub(r"\s+", "", text.lower())
    if k.startswith("self"):
        return "self"
    if k.startswith("spouse"):
        return "partner"
    if k.startswith("dependent"):
        return "children"
    return None


def _lines(words, box, chars=None):
    x0, top, x1, bot = box
    ws = [w for w in words if w["x0"] >= x0 - 1 and w["x1"] <= x1 + 1 and w["top"] >= top - 1 and w["bottom"] <= bot + 1]
    rows: list[list[dict]] = []
    for w in sorted(ws, key=lambda w: (w["top"], w["x0"])):
        if rows and abs(rows[-1][0]["top"] - w["top"]) <= SAME_LINE:
            rows[-1].append(w)
        else:
            rows.append([w])
    out = []
    for r in rows:
        r.sort(key=lambda w: w["x0"])
        text = " ".join(w["text"].strip() for w in r if w["text"].strip())
        fw = None
        if chars is not None:
            cs = sorted((c for c in chars if abs(c["top"] - r[0]["top"]) <= SAME_LINE and x0 - 1 <= c["x0"] and c["x1"] <= x1 + 1),
                        key=lambda c: c["x0"])
            cs = [c for c in cs]
            while cs and not cs[0]["text"].strip():
                cs.pop(0)
            if cs:
                end = next((i for i, c in enumerate(cs) if not c["text"].strip()), len(cs))
                fw = cs[end - 1]["x1"] - cs[0]["x0"]
        out.append({"top": r[0]["top"], "text": text, "n": sum(len(w["text"].split()) for w in r),
                    "x1": max(w["x1"] for w in r if w["text"].strip()) if text else 0, "fw": fw, "right": x1})
    return [l for l in out if l["text"]]


def _forced_break(prev, line):
    """True when the next line's first word would have fitted on the line before: the member pressed
    a line break there (a wrapped line only breaks when the next word doesn't fit)."""
    if prev.get("fw") is None or line.get("fw") is None or not prev.get("right"):
        return False
    room = prev["right"] - CELL_PAD - prev["x1"]
    return room > SPACE_W + line["fw"] + 2


def _paragraphs(lines, gap_new=NEW_ITEM_GAP, split_soft=False):
    """Group a cell's lines into paragraphs (entries). A gap under `gap_new` is the same entry, unless
    `split_soft` and the line was broken by hand (see _forced_break), which starts a new entry that
    can be re-joined later if the columns don't line up."""
    paras = []
    prev = None
    for l in lines:
        same = prev is not None and l["top"] - prev["top"] < gap_new
        if same and split_soft and _forced_break(prev, l):
            same = False
            soft = True
        else:
            soft = False
        if same:
            paras[-1]["text"] += " " + l["text"]
            paras[-1]["n"] += l["n"]
            paras[-1]["last"] = l["top"]
            paras[-1]["lx1"] = l.get("x1")
        else:
            paras.append({"top": l["top"], "last": l["top"], "text": l["text"], "n": l["n"], "blank": False, "soft": soft,
                          "lx1": l.get("x1"), "right": l.get("right"), "ffw": l.get("fw")})
        prev = l
    for p in paras:
        p["text"] = re.sub(r"\s+", " ", p["text"]).strip()
    return paras


def _entries(lines):
    """Alteration details: entries are 30pt or more apart. Inside one entry, each typed line
    (15pt apart) is kept on its own line, joined with a newline, so nothing is run together."""
    out = []
    for p in _paragraphs(lines):
        if out and p["top"] - out[-1]["last"] < ALT_ITEM_GAP:
            out[-1]["text"] += "\n" + p["text"]
            out[-1]["n"] += p["n"]
            out[-1]["last"] = p["last"]
        else:
            out.append(dict(p))
    return out


JOIN_END = re.compile(r"(\b(on|to|from|of|the|and|or|at|for|with|in|by|via|per|a|an)|[,(&/–-])\s*$", re.I)
JOIN_START = re.compile(r"^((and|or|of|to)\b|[&(-])", re.I)


def _continues(a, b):
    """Is paragraph b the rest of paragraph a, cut by a line break? Used for single-column lists only:
    a ran to the edge of the cell (the next word didn't fit), a ends on a joining word or an open
    bracket, or b starts with a joining word."""
    if a["blank"] or b["blank"]:
        return False
    full = a.get("lx1") and a.get("right") and b.get("ffw") is not None and \
        (a["right"] - CELL_PAD - a["lx1"]) < SPACE_W + b["ffw"]
    open_bracket = a["text"].count("(") > a["text"].count(")")
    return bool(full or open_bracket or JOIN_END.search(a["text"]) or JOIN_START.match(b["text"]))


def _join_continuations(paras):
    out = []
    for p in paras:
        if out and p["top"] is not None and out[-1]["last"] is not None and p["top"] - out[-1]["last"] < BLANK_LINE_GAP \
                and _continues(out[-1], p):
            out[-1] = dict(out[-1], text=out[-1]["text"] + " " + p["text"], n=out[-1]["n"] + p["n"], last=p["last"], lx1=p.get("lx1"))
        else:
            out.append(dict(p))
    return out


def _merge_down(paras, target):
    """Bring a column down to `target` entries by re-joining entries that were split, safest first:
    1) a piece carried over to the next page, 2) a piece that starts in lower case after one that
    doesn't end a sentence (a line break the member typed mid-sentence). Returns None if it can't."""
    ps = [dict(p) for p in paras]

    def joinable(i, rule):
        a, b = ps[i - 1], ps[i]
        if a["blank"] or b["blank"]:
            return False
        if rule == "soft":
            return b.get("soft", False)
        if rule == "page":
            return b.get("cont", False)
        return bool(re.match(r"^[a-z(&,-]", b["text"])) and not re.search(r"[.;:!?]$", a["text"])

    for rule in ("soft", "page", "lower"):
        i = 1
        while len([p for p in ps]) > target and i < len(ps):
            if joinable(i, rule):
                ps[i - 1]["text"] += " " + ps[i]["text"]
                ps[i - 1]["n"] += ps[i]["n"]
                del ps[i]
            else:
                i += 1
    return ps if len(ps) == target else None


def _events(pdf):
    """Everything in reading order: text lines outside tables, and tables."""
    ev = []
    for pi, pg in enumerate(pdf.pages):
        words = pg.extract_words(keep_blank_chars=True, x_tolerance=1.5)
        chars = pg.chars
        tables = pg.find_tables()
        boxes = [t.bbox for t in tables]
        free = [w for w in words if not any(b[0] - 1 <= w["x0"] and w["x1"] <= b[2] + 1 and b[1] - 1 <= w["top"] and w["bottom"] <= b[3] + 1 for b in boxes)]
        for l in _lines(free, (0, 0, pg.width, pg.height)):
            ev.append((pi, l["top"], "text", l["text"]))
        for t in tables:
            rows = []
            for r in t.rows:
                rows.append([(_lines(words, c, chars) if c else []) for c in r.cells])
            ev.append((pi, t.bbox[1], "table", rows))
    ev.sort(key=lambda e: (e[0], e[1]))
    return ev


def _cell_paras(cells):
    """Paragraphs for each value column of one owner row. Blank lines a member typed between entries
    are ignored: entries are matched across columns by order."""
    return [_paragraphs(c, split_soft=True) for c in cells]


def _pair_section(colnames, colparas):
    """Item k = entry k of every column. Columns are separate lists in the form, so they are matched by
    order, never by height on the page. If counts differ, split entries are re-joined (_merge_down); if
    they still differ, the row is kept whole (every entry, not paired) and flagged."""
    name = lambda ci: colnames[ci] if ci < len(colnames) else f"col{ci}"
    cols = []
    for ps in colparas:
        ps = list(ps)
        while ps and ps[-1]["blank"]:
            ps.pop()
        cols.append(ps)
    if len(cols) == 1:
        cols = [_join_continuations(cols[0])]
    live = [ps for ps in cols if ps]
    if not live:
        return [], True, False
    target = min(len(ps) for ps in live)
    merged = False
    if len(live) > 1 and len({len(ps) for ps in live}) > 1:
        fixed = []
        for ps in cols:
            if len(ps) > target:
                m = _merge_down(ps, target)
                if m is None:
                    break
                fixed.append(m)
                merged = True
            else:
                fixed.append(ps)
        else:
            cols = fixed
    counts = {len(ps) for ps in cols if ps}
    if len(colparas) == 1 or len(counts) == 1:
        n = max(len(ps) for ps in cols)
        items = []
        for k in range(n):
            fields = [[name(ci), ps[k]["text"]] for ci, ps in enumerate(cols) if k < len(ps) and not ps[k]["blank"]]
            items.append(fields)
        return items, True, merged
    # still uneven: keep the row as one entry, each column's lines exactly as written on the form
    whole = [[name(ci), "\n".join(p["text"] for p in ps if not p["blank"])] for ci, ps in enumerate(cols) if ps]
    return [whole], target == 1, merged


def parse_statement(data: bytes) -> dict:
    import pdfplumber

    pdf = pdfplumber.open(io.BytesIO(data))
    if not any(pg.chars for pg in pdf.pages):
        return {"scanned": True}
    section = None
    in_alts = False
    block = 0
    sec_buckets: dict[tuple, dict] = {}
    alt_buckets: dict[tuple, dict] = {}
    alts: list[dict] = []
    warnings: list[str] = []
    words_in = 0
    alt_words = [0]
    notes: list[str] = []
    last_cols = None
    last_kind = None
    last_owner = None

    def close_block(submitted, processed):
        for (b, typ, owner), bk in list(alt_buckets.items()):
            if b != block:
                continue
            labels = [p for p in bk["labels"] if not p["blank"]]
            details = [p for p in bk["details"] if not p["blank"]]
            if len(details) > len(labels) > 0:
                m = _merge_down(details, len(labels))
                if m is not None:
                    details = m
                    notes.append(f"alteration {typ} {submitted}: re-joined an entry split by a page break")
            cats = {re.match(r"^(\d{1,2})\.", a["text"]).group(1) if re.match(r"^(\d{1,2})\.", a["text"]) else a["text"] for a in labels}
            if len(labels) == len(details):
                pairs = list(zip(labels, details))
            elif len(cats) == 1 and labels:
                pairs = [(labels[0], d) for d in details]   # one category for all, so every entry belongs to it
                notes.append(f"alteration {typ} {submitted}: {len(details)} entries under {len(labels)} label(s) of one category")
            else:
                warnings.append(f"alteration {typ} {submitted}: {len(labels)} item labels but {len(details)} entries; entries kept, category from the nearest label")
                pairs = []
                for d in details:
                    a = max((a for a in labels if a["page"] < d["page"] or (a["page"] == d["page"] and a["top"] <= d["top"] + 2)),
                            key=lambda a: (a["page"], a["top"]), default=labels[0] if labels else None)
                    pairs.append((a, d))
            for a, d in pairs:
                num = re.match(r"^(\d{1,2})\.", (a or {}).get("text", ""))
                sec = num.group(1) if num else None
                sec = "2i" if sec == "2" else sec
                if NA.match(d["text"]):
                    continue
                alts.append({"type": typ, "who": owner, "item": (a or {}).get("text", ""),
                             "key": SECTIONS.get(sec, ("otherInterest", ""))[0], "details": d["text"],
                             "submitted": submitted, "processed": processed, "paired": len(labels) == len(details) or len(cats) == 1})
            del alt_buckets[(b, typ, owner)]

    submitted = None
    for pi, top, kind, payload in _events(pdf):
        if kind == "text":
            t = payload
            m = re.match(r"^(1[0-4]|[1-9])\.\s+\S", t)
            if m and not in_alts and not re.match(r"^\d\.\s+(It is suggested|The information which|If there is insufficient)", t):
                section = m.group(1)
                if section == "2":
                    section = "2i"
            elif re.match(r"^\(ii\)\s", t) and section in ("2i", "2ii"):
                section = "2ii"
            elif re.search(r"notification of alteration", t, re.I):
                in_alts = True
            elif m2 := re.match(r"^Submitted Date:\s*(\d{1,2}/\d{1,2}/\d{4})", t):
                submitted = m2.group(1)
            elif m3 := re.match(r"^Processed by Registrar.*?(\d{1,2}/\d{1,2}/\d{4})", t):
                close_block(submitted, m3.group(1))
                block += 1
                submitted = None
            continue
        rows = payload
        if not rows:
            continue
        head_txt = [" ".join(l["text"] for l in c) for c in rows[0]]
        first = head_txt[0].strip()
        joined = " ".join(head_txt)
        typ = "add" if re.search(r"\bADDITION\b", joined) else "remove" if re.search(r"\bDELETION\b", joined) else None
        cols = [re.sub(r"^(ADDITION|DELETION)\s*", "", h).strip() for h in head_txt[1:]]
        if first == "" and len(rows[0]) >= 2 and (typ or cols and all(c in HEADER_WORDS for c in cols)):
            body = rows[1:]
            tkind = ("alt", typ) if typ else ("section", None)
            carried = False
        elif (first == "" or who_of(first)) and last_kind:
            body, cols, tkind = rows, last_cols, last_kind   # the same table carried over to a new page
            carried = first == ""
        else:
            continue  # the name box, notes box etc.
        if tkind[0] == "section" and (in_alts or section is None):
            continue
        last_kind, last_cols = tkind, cols
        for r in body:
            if not r:
                continue
            owner = who_of(" ".join(l["text"] for l in r[0])) or last_owner
            last_owner = owner
            cells = r[1:]
            words_in += sum(l["n"] for c in cells for l in c)
            if tkind[0] == "section":
                bk = sec_buckets.setdefault((section, owner), {"cols": cols, "paras": [[] for _ in cols]})
                for ci, ps in enumerate(_cell_paras(cells)):
                    if carried and ps:
                        ps[0]["cont"] = True
                    if ci < len(bk["paras"]):
                        bk["paras"][ci].extend(ps)
            else:
                bk = alt_buckets.setdefault((block, tkind[1], owner), {"labels": [], "details": []})
                if cells:
                    ps = _paragraphs(cells[0])
                    alt_words[0] += sum(p["n"] for p in ps)
                    bk["labels"].extend(dict(p, page=pi) for p in ps)
                if len(cells) > 1:
                    ps = _entries(cells[1])
                    alt_words[0] += sum(p["n"] for p in ps)
                    if carried and ps:
                        ps[0]["cont"] = True
                    bk["details"].extend(dict(p, page=pi) for p in ps)
    if alt_buckets:
        close_block(submitted, None)
        warnings.append("alterations at the end without a processed date")

    out_sections: dict[str, dict] = {}
    words_out = 0
    for (sec, owner), bk in sec_buckets.items():
        words_out += sum(p["n"] for ps in bk["paras"] for p in ps)
        items, paired, merged = _pair_section(bk["cols"], bk["paras"])
        uneven = len(items) == 1 and any("\n" in v for _, v in items[0])
        if not paired:
            warnings.append(f"section {sec} ({owner}): columns have different numbers of entries; kept as one combined entry")
        elif uneven:
            notes.append(f"section {sec} ({owner}): one entry written over several lines")
        elif merged:
            notes.append(f"section {sec} ({owner}): re-joined an entry split by a line break or page break")
        key, label = SECTIONS[sec]
        for fields in items:
            if not fields or all(NA.match(v) for _, v in fields):
                continue
            out_sections.setdefault(sec, {"key": key, "label": label, "items": []})["items"].append(
                {"who": owner, "fields": fields, "paired": paired})
    words_out += alt_words[0]
    return {"scanned": False, "sections": out_sections, "alterations": alts,
            "coverage": {"words_in_tables": words_in, "words_kept": words_out}, "warnings": warnings, "notes": notes}


def collect() -> None:
    """Download every member's statement from the register and read it. Runs weekly on GitHub."""
    from common import fetch, load_evidence, now_iso, save_evidence  # noqa: E402

    reg = load_evidence("registers", "interests")
    out = {}
    for row in reg["data"]["house"]:
        try:
            data = fetch(row["url"], binary=True)
            parsed = parse_statement(data)
            parsed["bytes"] = len(data)
        except Exception as e:  # keep going; the check reports members without a reading
            parsed = {"error": str(e)[:200]}
        parsed["url"] = row["url"]
        parsed["updated"] = row["updated"]
        parsed["fetched"] = now_iso()
        out[row["url"]] = parsed
    save_evidence("registers", "house_statements", {"statements": out},
                  meta={"source": "https://www.aph.gov.au/Senators_and_Members/Members/Register",
                        "how": "each statement PDF downloaded and read table by table (pipeline/collect/house_register.py)"})


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for f in sys.argv[1:]:
            print(json.dumps(parse_statement(Path(f).read_bytes()), indent=1, ensure_ascii=False)[:6000])
    else:
        collect()
