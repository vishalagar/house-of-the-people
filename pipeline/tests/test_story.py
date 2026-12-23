from atlas.publish.story import best_sentence, river


def test_quote_is_short_whole_and_spelled_right():
    known = {"the", "farmers", "need", "water", "and", "fair", "price", "for", "their", "crop", "every", "year", "this", "house", "must", "act"}
    good = "The farmers need water and the farmers need fair price for their crop every year."
    bad = "The fanners need watcr and fair price for their crop every year this House must act."
    long = "The farmers need water " + "and water " * 30 + "now."
    assert best_sentence(f"{bad} {good} {long}", ["farmers", "price"], known) == (2, good)
    assert best_sentence(bad, ["price"], known) is None


def test_river_shares_are_of_each_years_topic_words():
    data = [(3, 1962, 1, 30, ["a"]), (3, 1962, 2, 10, ["a"]), (16, 2014, 1, 5, ["b"])]
    got = river(data, {1: ["x"], 2: ["y"]})
    assert got["years"] == [1962, 2014]
    assert got["topics"][0] == {"topic": 1, "words": ["x"], "name": None, "ai_named": False, "share": [0.75, 1.0], "sitting_ids": [["a"], ["b"]]}


def test_topic_names_apply_only_while_the_top_words_match(tmp_path):
    from atlas.publish.story import topic_names
    f = tmp_path / "n.csv"
    f.write_text("topic,top_words,ai_name,reviewed\n1,railway railways train trains,Railways,no\n2,water river drought,Water,yes\n3,a b c,,no\n")
    got = topic_names({1: ["railway", "railways", "train"], 2: ["farmers", "price", "food"], 3: ["a", "b", "c"]}, f)
    assert got == {1: {"name": "Railways", "ai": True}}


def test_the_names_file_is_the_one_in_the_repo():
    import csv

    from atlas.publish.story import NAMES
    rows = list(csv.DictReader(NAMES.open()))
    assert NAMES.parent.name == "topics" and NAMES.parent.parent.name == "data"
    assert rows and all(2 <= len(r["ai_name"].split()) + (r["ai_name"].count(" ") == 0) * 1 <= 5 for r in rows)
    assert {r["reviewed"] for r in rows} <= {"yes", "no"}
