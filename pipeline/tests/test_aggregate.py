from collections import Counter
from pathlib import Path

from atlas.aggregate.logodds import log_odds, tokens
from atlas.enrich.parties import UNVERIFIED, canonical, load_status, side_on

STATUS = Path(__file__).resolve().parents[2] / "data" / "party_status" / "party_status.csv"


def test_party_codes():
    assert canonical("Congress") == canonical("INC") == "INC"
    assert canonical("BLSP") == "RLSP" and canonical("NPEP") == "NPP"
    assert canonical(None) == UNVERIFIED


def test_side_follows_dates_in_party_status():
    rows = load_status(STATUS)
    assert side_on(rows, 16, "TDP", "2018-03-15")[0] == "government"
    assert side_on(rows, 16, "TDP", "2018-03-16")[0] == "opposition"
    assert side_on(rows, 16, "JD(U)", "2017-08-19")[0] == "government"
    assert side_on(rows, 16, "INC", "2016-01-01")[0] == "opposition"
    assert side_on(rows, 3, "INC", "1963-05-01")[0] == "government"
    assert side_on(rows, 3, "SWA", "1963-05-01")[0] == "opposition"
    assert side_on(rows, 3, "IND", "1963-05-01")[0] == "independent"
    assert side_on(rows, 16, UNVERIFIED, "2016-01-01")[0] == "unknown"
    assert side_on(rows, 16, "PMK", "2016-01-01")[1] == "needs_review"


def test_log_odds_finds_each_sides_words():
    gov = Counter(tokens("railway trains railway station production " * 20))
    opp = Counter(tokens("farmers drought farmers prices production " * 20))
    z = log_odds(gov, opp, gov + opp, prior_size=100)
    assert z["railway"] > 2 and z["farmers"] < -2 and abs(z["production"]) < 1
    assert "minister" not in tokens("the Minister said")
