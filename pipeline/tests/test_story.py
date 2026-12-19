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
    assert got["topics"][0] == {"topic": 1, "words": ["x"], "share": [0.75, 1.0], "sitting_ids": [["a"], ["b"]]}
