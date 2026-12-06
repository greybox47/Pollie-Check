"""Run: python -m pytest tests  (or: python tests/test_parsers.py)
Each parser is tested against a real page saved from the official source."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "collect")]
FX = ROOT / "tests" / "fixtures"

import aph_members, votes, ipea  # noqa: E402


def test_aph_search():
    p = aph_members.parse_search_page((FX / "aph_search_item.html").read_text(), "house")
    assert p[0]["name"] == "Mr Basem Abdo MP"
    assert p[0]["href"].endswith("MPID=316915")
    assert p[0]["fields"]["Party"] == ["Australian Labor Party"]
    assert "Connect" not in p[0]["fields"]


def test_aph_profile():
    p = aph_members.parse_profile((FX / "aph_profile_hume.html").read_text())
    assert p["top"]["Positions"] == ["Deputy Leader of the Opposition"]
    assert p["service"][0].startswith("Elected to the Senate for Victoria 2016")
    assert "Deputy Leader of the Opposition from 13.2.2026." in p["party_positions"]
    assert all("to 2" not in x for x in p["party_positions"] if "from" in x)  # only current roles
    assert p["personal"] == ["Born: 30.4.1971, Melbourne, Australia"]


def test_tvfy_division():
    d = votes.parse_division((FX / "tvfy_division.html").read_text())
    assert d["when"] == "25th Jun 2026, 2:22 PM"
    assert d["outcome"] == "Passed by a small majority"
    assert d["votes"][0] == ["/people/senate/wa/fatima_payman", "Fatima Payman", "Absent"]
    assert d["votes"][1][2] == "Yes"
    assert d["oa"].startswith("https://www.openaustralia.org.au/")
    assert any("r7493" in h for _, h in d["bills"])


def test_debate_question():
    h = (FX / "oa_debate.html").read_text()
    assert votes.question_at(h, "2:22 PM").startswith("The question now is that the remaining stages")
    assert votes.question_at(h, "9:00 PM") is None


def test_ipea_totals():
    agg = ipea.aggregate((FX / "ipea_sample.csv").read_text())
    # totals worked out independently in a browser from the same IPEA file
    assert abs(agg["offices"]["KHAP"]["total"] - 337755.19) < 0.01
    assert abs(agg["offices"]["ZAPP"]["total"] - 174591.08) < 0.01


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
