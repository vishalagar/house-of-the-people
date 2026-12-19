from atlas.link.match import MIN_CONFIDENCE, candidates, match
from atlas.link.names import name_key, romanise
from atlas.link.roster import Member, parse_page
from atlas.link.stage import link_chair, ministers_observed


def member(mid: int, first: str, last: str, seat: str = "") -> Member:
    return Member(mid, 3, "Shri", first, last, f"{first} {last}".strip(), "Male", "X", "S",
                  seat, "3")


ROSTER = [
    member(1, "Satish Chandra", "Samanta", "Tamluk"),
    member(2, "Gulzarilal", "Nanda", "Sabarkantha"),
    member(3, "Vijaya", "Ananda"),
    member(4, "Kotha", "Raghuramaiah"),
    member(5, "Sougata", "Ray", "Dum Dum"),
    member(6, "Kinjarapu", "Rammohan Naidu"),
    member(7, "Vinod Kumar", "Boianapalli"),
    member(8, "Vinod Kumar", "Sonkar"),
    member(9, "Kapur", "Singh"),
    member(10, "Daljit", "Singh"),
    member(11, "Salam Tonbi", "Singh"),
    member(12, "Mani Ram", "Bagri"),
    member(13, "Hukam", "Singh"),
]
POOL = candidates(ROSTER)


def test_name_keys_fold_spelling_and_script():
    assert name_key("Shri S. M, Banerjee") == "s m banerji"
    assert name_key("श्री हुकुम सिंह") == name_key("Hukum Singh") == "hukum sin"
    assert name_key("डॉ. एम. तंबिदुरै") == "m tanbidurai"
    assert romanise("बागड़ी") == "bagari"


def test_match_full_names_initials_and_surnames():
    assert match("Shri S. C. Samanta", None, POOL).member_id == 1
    assert match("Shri Nanda", None, POOL).member_id == 2  # not Vijaya Ananda
    assert match("Shri Raghuramaiah", None, POOL).member_id == 4
    assert match("PROF. SAUGATA ROY", None, POOL).member_id == 5
    assert match("SHRI RAM MOHAN NAIDU KINJARAPU", None, POOL).member_id == 6
    assert match("श्री बागड़ी", None, POOL).member_id == 12


def test_ambiguous_or_weak_matches_stay_unattributed():
    for label in ("Shri Singh", "SHRI VINOD KUMAR", "Shri T. N. Singh", "SHRI ARUN JAITLEY"):
        link = match(label, None, POOL)
        assert link.member_id is None and link.confidence < MIN_CONFIDENCE, label


def test_chair_links_only_speaker_and_deputy_after_they_took_the_chair():
    officers = {"speaker": (13, "1962-04-17"), "deputy_speaker": (2, "1962-04-23")}
    assert link_chair("Mr. Speaker", "1962-05-01", officers).member_id == 13
    assert link_chair("Mr. Deputy-Speaker", "1962-05-01", officers).member_id == 2
    assert link_chair("Mr. Speaker", "1962-04-16", officers).member_id is None  # pro tem
    assert link_chair("HON. CHAIRPERSON", "1962-05-01", officers).method == \
        "unattributed:chair_panel"


def test_roster_page_drops_contact_details():
    payload = {"metaDatasDto": {"totalPages": 3}, "membersDtoList": [{
        "mpsno": 2654, "initial": "Dr.", "firstName": "Farooq", "lastName": "Abdullah",
        "mpFirstLastName": "Farooq Abdullah", "gender": "Male", "partySname": "J&KNC",
        "stateName": "Jammu and Kashmir", "constName": "Srinagar", "lsExpr": "7,15,16,17",
        "email": ["x@example.org"], "phone": ["000"], "dob": "1937-10-21"}]}
    members, pages = parse_page(payload, 16)
    assert pages == 3 and members[0].member_id == 2654
    assert not {"email", "phone", "dob"} & set(members[0].__dataclass_fields__)


def test_ministers_observed_by_date():
    rows = [{"role": "minister", "minister_name": "Shri Swaran Singh", "lok_sabha": 3,
             "date": "1962-05-01", "speech_id": "a", "member_id": 9,
             "speaker_raw": "The Minister of Railways (Shri Swaran Singh)"}] * 2
    out = ministers_observed(rows)
    assert len(out) == 1 and out[0]["title"] == "The Minister of Railways"


def test_tcpd_seat_and_party_for_that_lok_sabha():
    from dataclasses import replace

    from atlas.link.tcpd import Winner, assign, same_party

    roster = [replace(member(1, "Indrajit", "Gupta", "Midnapore"), state="West Bengal"),
              replace(member(2, "Lal Krishna", "Advani"), state="Gujarat")]
    winners = [Winner(3, "west bengal", "Calcutta South West", "INDRAJIT GUPTA", "CPI", 1962,
                      False, "p1"),
               Winner(3, "gujarat", "Gandhinagar", "L.K. ADVANI", "BJP", 1962, False, "p2")]
    got = {s.member_id: s for s in assign(roster, winners)}
    assert got[1].constituency == "Calcutta South West" and got[1].source == "tcpd"
    assert got[2].source == "tcpd"  # full name matched to initials + surname
    assert same_party("Congress", "INC") and same_party("AIADMK", "ADMK")
    assert not same_party("CP(M)", "CPI")


def test_cabinet_short_names_typos_and_rajya_sabha_names():
    from atlas.link.cabinet import Post, find_minister, portfolio_matches, rs_display_name

    posts = [Post("MANEKA GANDHI", "Women and Child Development", "CM", "2014-05-27",
                  "2019-05-30", "Lok Sabha", 16),
             Post("ANANTH KUMAR", "Chemicals and Fertilizers", "CM", "2014-05-27",
                  "2018-11-12", "Lok Sabha", 16)]
    assert find_minister("SHRIMATI MANEKA SANJAY GANDHI", "2017-08-11", posts)[0].name == \
        "MANEKA GANDHI"
    assert find_minister("SHRI ANANTHKUMAR", "2018-07-18", posts)[0].name == "ANANTH KUMAR"
    assert find_minister("SHRI ANANTHKUMAR", "2019-01-01", posts) == []  # left office
    finance = [Post("X", "Finance", "MoS", "", "", "Lok Sabha", 16)]
    assert portfolio_matches("THE MINISTER OF STATE IN THE MINISTRY OF FINANACE", finance)
    assert rs_display_name("Sitharaman Nirmala, Shrimati") == "Nirmala Sitharaman"


def test_rajya_sabha_member_by_name_and_term():
    from atlas.link.cabinet import RsTerm, find_rs_member_scored

    terms = [RsTerm("RS1", "Jaisukhlal Hathi", "1962-04-03", "1968-04-02", "INC", "Gujarat"),
             RsTerm("RS2", "Lakshmi N. Menon", "1960-04-03", "1966-04-02", "INC", "Kerala"),
             RsTerm("RS3", "Ram Hathi", "1970-04-03", "1976-04-02", "INC", "Bihar")]
    found = find_rs_member_scored("Shri Hathi", "1963-05-01", terms)
    assert found and found[0].rs_id == "RS1" and found[1] >= 0.85
    assert find_rs_member_scored("Shrimati Lakshmi Menon", "1963-05-01", terms)[0].rs_id == "RS2"
    assert find_rs_member_scored("Shrimati Lakshmi Menon", "1967-05-01", terms) is None


def test_subset_rule_rejects_noise():
    pool = candidates([member(1, "D.P.", "Karmarkar"), member(2, "Faridul Haq", "Ansari"),
                       member(3, "Narla", "Venkateswara Rao"),
                       member(4, "Rajeshwar Prasad Narain", "Sinha")])
    for label in ("Shri 5. K. Dey", "Shri है, K. Malviya", "Shri L. N. 23 Oral Answers Mishra",
                  "Shri Suvtya Narayan Sinha"):
        assert match(label, None, pool).member_id is None, label


def test_word_rule_rejects_lookalike_surnames():
    pool = candidates([member(1, "Bhagwat Narain", "Bhargava"), member(2, "A.T. (Nana)", "Patil"),
                       member(3, "Sougata", "Ray"), member(4, "Kishen", "Pattanayak")])
    assert match("Shri Bhagavati", None, pool).member_id is None
    assert match("श्री नाना पटोले", None, pool).member_id is None
    assert match("PROF. SAUGATA ROY", None, pool).member_id == 3
    assert match("Shri Kishan Pattnayak", None, pool).member_id == 4


def test_1960s_label_spellings():
    from atlas.link.names import name_key, name_keys

    assert name_key("Shri 8. M. Banerjee") == "x m banerji"
    assert name_key("Shri Ss. M. Banerjee") == "s m banerji"
    assert name_key("श्री स० का० पाटिल") == "s k patil"
    assert "bade" in name_keys("श्री बड़े") and "bare" in name_keys("श्री बड़े")
    pool = candidates([member(1, "Satish Mohan", "Banerjee"), member(2, "Ram Chandra", "Bade"),
                       member(3, "Tridib", "Chaudhuri"), member(4, "Manubhai", "Shah")])
    assert match("Shri 8. M. Banerjee", None, pool).member_id == 1
    assert match("श्री बड़े", None, pool).member_id == 2
    assert match("Shri Tridib Kumar Chaudhuri", None, pool).member_id == 3
    assert match("Shri Manubhal Shah", None, pool).member_id == 4


def test_consonant_skeleton_needs_similar_words():
    pool = candidates([member(1, "Tara Shankar", "Banerjee"), member(2, "Sougata", "Ray")])
    assert match("Shri Shinkre", None, pool).member_id is None
    assert match("PROF. SAUGATA ROY", None, pool).member_id == 2


def test_rajya_sabha_minister_under_a_plain_name_label_is_linked():
    from atlas.link.cabinet import Post, RsTerm
    from atlas.link.stage import with_cabinet_link

    posts = [Post("NIRMALA SITHARAMAN", "Finance", "CM", "2019-05-30", "", "Rajya Sabha", 17)]
    terms = [RsTerm("RS1", "Nirmala Sitharaman", "2016-07-01", "2022-06-30", "BJP", "Karnataka")]
    row = {"role": "member", "member_id": None, "speaker_raw": "SHRIMATI NIRMALA SITHARAMAN",
           "minister_name": None, "date": "2020-02-11", "lok_sabha": 17}
    got = with_cabinet_link(row, posts, terms, [])
    assert (got["rs_member_id"], got["member_name"]) == ("RS1", "Nirmala Sitharaman")
    assert with_cabinet_link({**row, "date": "2018-01-01"}, posts, terms, [])["rs_member_id"] is None


def test_cabinet_outranks_a_fuzzy_match_to_an_mp():
    from atlas.link.cabinet import Post, RsTerm
    from atlas.link.stage import label_order, with_cabinet_link

    posts = [Post("MANMOHAN SINGH", "Prime Minister", "PM", "2004-05-22", "2009-05-22", "Rajya Sabha", 14)]
    terms = [RsTerm("RS9", "Manmohan Singh", "2001-06-15", "2007-06-14", "INC", "Assam")]
    row = {"role": "minister", "member_id": 5, "member_name": "Mohan Singh", "member_party": "SP",
           "speaker_raw": "THE PRIME MINISTER (DR. MANMOHAN SINGH)", "confidence": 0.9, "method": "fuzzy",
           "minister_name": "DR. MANMOHAN SINGH", "date": "2005-03-01", "lok_sabha": 14}
    got = with_cabinet_link(row, posts, terms, [])
    assert (got["member_id"], got["rs_member_id"]) == (None, "RS9")
    mp = {**row, "role": "member", "speaker_raw": "SHRI MOHAN SINGH", "minister_name": None}
    assert with_cabinet_link(mp, posts, terms, [])["member_id"] == 5
    wrong = {**row, "minister_name": "KUMARI SEWA", "speaker_raw": "THE MINISTER (KUMARI SEWA)",
             "member_name": "Kavuri Samba Siva Rao"}
    assert with_cabinet_link(wrong, posts, terms, [])["member_id"] is None
    assert label_order("Sitharaman Nirmala", "SHRIMATI NIRMALA SITHARAMAN") == "Nirmala Sitharaman"
