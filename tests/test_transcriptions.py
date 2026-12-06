"""Hand copies of the picture-only House statements (Albanese, Gosling, Katter)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

from build import _form_id, _house_glance, load_transcriptions  # noqa: E402

COPIES = load_transcriptions()


def cat(name, key):
    t = next(t for t in COPIES.values() if t["name"] == name)
    return next(c for c in _house_glance(t["_hs"]) if c["key"] == key)


def test_all_three_copies_load():
    assert sorted(t["name"] for t in COPIES.values()) == ["Anthony Albanese", "Bob Katter", "Luke Gosling"]


def test_crossed_out_entries_are_shown_but_not_counted():
    travel = cat("Luke Gosling", "sponsoredTravelOrHospitality")
    crossed = [e["t"] for e in travel["entries"] if e.get("crossed")]
    assert crossed == ["Supercars VIP", "Brewers Association Lunch", "Excellence in Building and Construction Awards"]
    assert travel["count"] == 2  # the handwritten flights + the Darwin Cup tickets added 6/8/26
    trusts = cat("Bob Katter", "trusts")
    assert trusts["count"] == 1 and trusts["others"] == []  # his wife's trust line is crossed out on the form


def test_removal_lodged_with_the_statement_does_not_lower_the_count():
    m = cat("Luke Gosling", "memberships")
    assert m["count"] == 15  # CPSU's deletion was lodged the same day and CPSU is not on the list
    assert any(e["t"] == "CPSU" and e["src"] == "removal" for e in m["entries"])


def test_albanese_gifts_all_come_from_the_change_notices_with_dates_and_pages():
    g = cat("Anthony Albanese", "gifts")
    assert g["count"] == 48 and g["others"] == ["partner"]
    assert all(e["src"] == "added" and e["date"] and e["page"] for e in g["entries"])
    assert len(g["entries"]) == 50


def test_a_new_version_of_the_file_is_noticed():
    old = "https://static.aph.gov.au/x/Katter_48P.pdf?rev=aaa&hash=1"
    assert _form_id(old)[0] == _form_id("https://static.aph.gov.au/x/Katter_48P.pdf?rev=bbb")[0]
    assert _form_id(old) != _form_id("https://static.aph.gov.au/x/Katter_48P.pdf?rev=bbb")
    assert _form_id(old) == _form_id("https://static.aph.gov.au/x/Katter_48P.pdf?rev=AAA&hash=2")
