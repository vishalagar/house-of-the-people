from atlas.segment.speakers import find_turns, normalise_name

SAMPLE = """MR. SPEAKER: The House will now take up Question Hour.
SHRI A.B. SINGH (Patna): Sir, I want to ask about the floods.
THE MINISTER OF AGRICULTURE (SHRI C.D. RAO): The Government is aware.
श्री राम कृपाल यादव : अध्यक्ष जी, मेरा प्रश्न है।
"""


def test_finds_all_turns():
    turns = find_turns(SAMPLE)
    assert [t.role for t in turns] == ["chair", "member", "minister", "member"]


def test_constituency_and_minister_name():
    turns = find_turns(SAMPLE)
    assert turns[1].constituency == "Patna"
    assert turns[2].minister_name == "SHRI C.D. RAO"


def test_normalise_name():
    assert normalise_name("SHRI A.B. SINGH") == "a b singh"
    assert normalise_name("श्री राम कृपाल यादव") == "राम कृपाल यादव"
