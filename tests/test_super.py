"""Super rules: which scheme, when a pension can start, and the lump-sum option."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

from build import joined_before, lump_sum_now, returned_year, super_info  # noqa: E402
from common import load_config  # noqa: E402

RULES = load_config("super_rules.json")
TODAY = date(2026, 12, 5)


def person(service, total=239270, born="1.1.1970"):
    return {"service": service, "born": born, "pay": {"total": total, "atLeast": False, "ministerial": None, "officeHolder": None}}


def test_2001_general_election_is_not_before_cutoff():
    svc = ["Elected to the House of Representatives for Ballarat, Victoria, 2001. Re-elected 2004."]
    assert joined_before(svc, 2001, "2001-11-10") is False
    assert joined_before(svc, 2001, "2004-10-09") is True


def test_2001_by_election_counts_as_before():
    svc = ["Elected to the House of Representatives for Aston, Victoria, at by-election 14.7.2001."]
    assert joined_before(svc, 2001, "2001-11-10") is True


def test_2004_general_election_is_new_scheme():
    info = super_info(person(["Elected to the House of Representatives for X, 2004. Re-elected 2007."]), RULES, 239270, TODAY)
    assert info["scheme"] == "PSA2004"
    assert info["psa"]["amount"] == round(239270 * 0.154)


def test_break_means_both_schemes():
    svc = ["Elected to the House of Representatives for Oxley, Queensland, 1996. Defeated at general elections 1998. Elected to the Senate for Queensland 2016."]
    info = super_info(person(svc), RULES, 239270, TODAY)
    assert info["scheme"] == "BOTH" and info["returned"] == 2016
    assert returned_year(svc) == 2016


def test_pcss_pension_and_super_salary():
    info = super_info(person(["Elected to the House of Representatives for Grayndler, 1996. Re-elected 1998."], born="2.3.1963"), RULES, 239270, TODAY)
    c = info["pcss"]
    assert c["superSalary"] == 239270 - 49970
    assert c["pensionPct"] == 75 and c["pension"] == round(189300 * 0.75)
    assert c["anyAge"] is True
    assert c["lumpSumNow"]["factor"] == 10


def test_lump_sum_factor_drops_after_65():
    # 81 years 6 months: 198 months over 65 -> 10 - 198/24 = 1.75
    r = lump_sum_now(141975, "22.5.1945", RULES["pcss"]["lump_sum"], TODAY)
    assert r["factor"] == 1.75 and r["amount"] == round(141975 * 0.5 * 1.75)
