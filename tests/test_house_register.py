"""House statements are read from the member's own PDF form. These two are real statements
(images removed to keep them small), checked by eye against the original forms."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))
sys.path.insert(0, str(HERE.parent / "pipeline" / "collect"))

from house_register import parse_statement  # noqa: E402


def items(d, sec, who=None):
    return [dict(i["fields"]) for i in d["sections"].get(sec, {}).get("items", []) if who in (None, i["who"])]


def test_abdo_every_word_kept_and_paired():
    d = parse_statement((HERE / "fixtures" / "house_statement_abdo.pdf").read_bytes())
    assert d["coverage"]["words_in_tables"] == d["coverage"]["words_kept"]
    assert items(d, "3") == [{"Location": "Greenvale, VIC", "Purpose for which owned": "Residential"}]
    assert items(d, "6") == [
        {"Nature of liability": "Mortgage on residential home", "Creditor": "Commonwealth Bank of Australia"},
        {"Nature of liability": "Credit Card", "Creditor": "Commonwealth Bank of Australia"},
    ]
    assert len(items(d, "8", "partner")) == 4
    adds = [(a["key"], a["details"], a["submitted"]) for a in d["alterations"] if a["type"] == "add"]
    assert ("sponsoredTravelOrHospitality", "Qantas Chairmans Lounge membership", "18/08/2025") in adds
    assert ("gifts", "ETU contribution to catering for Maiden Speech event (valued at $620.40)", "18/08/2025") in adds
    assert ("otherInterest", "Spouse receiving Paid Parental Leave", "10/10/2025") in adds
    assert not d["warnings"]


def test_young_columns_matched_by_order_not_height():
    # On the form the third and fourth 'Nanango' sit lower than their purposes; they still pair in order.
    d = parse_statement((HERE / "fixtures" / "house_statement_young.pdf").read_bytes())
    assert d["coverage"]["words_in_tables"] == d["coverage"]["words_kept"]
    own = items(d, "3", "self")
    assert [i["Location"] for i in own] == ["Caboolture", "Buderim", "Nanango", "Nanango", "Nanango"]
    assert own[2]["Purpose for which owned"] == "Investment property (Held in TAY Super)"
    assert own[3]["Purpose for which owned"] == "Residential block (Held in Young Family Trust)"
    assert own[4]["Purpose for which owned"] == "Investment property (Held in Young Family Trust)"
