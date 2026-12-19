from atlas.aggregate.logodds import word_tokens


def test_word_tokens_keeps_english_and_hindi_content_words():
    toks = word_tokens("The railway budget के लिए किसान और रेलवे")
    assert "railway" in toks and "budget" in toks
    assert "किसान" in toks and "रेलवे" in toks
    assert "के" not in toks and "the" not in toks
