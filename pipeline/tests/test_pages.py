from atlas.aggregate.pages import home_page, word_tokens


def test_word_tokens_keeps_english_and_hindi_content_words():
    toks = word_tokens("The railway budget के लिए किसान और रेलवे")
    assert "railway" in toks and "budget" in toks
    assert "किसान" in toks and "रेलवे" in toks
    assert "के" not in toks and "the" not in toks


def _gov(ls3, ls16):
    def block(vals):
        return {"sittings": [{"sitting_id": f"s{i}", "government_share": v} for i, v in enumerate(vals)]}
    return {"lok_sabhas": {3: block(ls3), 16: block(ls16)}}


def test_home_page_findings_carry_ids_and_median():
    topics = {"topics": [
        {"words": ["a", "b", "c"], "gap_points": 3.0, "speech_ids": ["x"]},
        {"words": ["d", "e", "f"], "gap_points": -9.0, "speech_ids": ["y", "z"]}]}
    leaders = {"lok_sabhas": {"3": [{"name": "N", "words": 10, "pm": True, "speech_ids": ["q"]}]}}
    out = home_page(_gov([0.6, 0.7, None, 0.8], [0.5]), topics, leaders)["findings"]
    kinds = [f["kind"] for f in out]
    assert kinds == ["gov_share", "topic_gap", "leader"]
    assert out[0]["values"] == {"ls3": 0.7, "ls16": 0.5}
    assert out[0]["sitting_ids"]
    assert out[1]["values"]["gap_points"] == -9.0 and out[1]["speech_ids"] == ["y", "z"]
    assert out[2]["speech_ids"] == ["q"]
