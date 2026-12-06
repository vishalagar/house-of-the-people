from atlas.extract.clean import (
    adjournments,
    dehyphenate,
    flatten_ocr,
    nfc,
    running_heads,
    strip_edges,
    time_markers,
)
from atlas.extract.route import (
    PageStats,
    devanagari_share,
    dictionary_hit_rate,
    legacy_font_share,
    quality_score,
    route_page,
)

ENGLISH = "The Minister of Finance said that the Bill is before the House and the question is put."
MOJIBAKE = "àÉä®ÉÒ ºÉ®BÉEÉ® º´ÉSU >óVÉÉÇ {É® +ÉiªÉÉÊvÉBÉE VÉÉä® näiÉÉÒ cè"


def page(day: str, n: int, body: str) -> str:
    return f"{day}\n{n}\n{body}\nWritten Answers\nCHAITRA {n:02d}, 1940 (Saka)\n"


def test_route_born_digital():
    assert route_page(PageStats(900, 0, 0.0, ("Times New Roman",)), ENGLISH) == "born_digital"


def test_route_scan_with_invisible_ocr_layer():
    assert route_page(PageStats(900, 880, 0.98, ()), ENGLISH) == "scan_ocr"


def test_route_scan_without_text_and_empty():
    assert route_page(PageStats(0, 0, 1.0, ()), "") == "scan_no_text"
    assert route_page(PageStats(5, 0, 0.0, ()), "12") == "empty"


def test_route_legacy_hindi_font():
    stats = PageStats(900, 0, 0.0, ("FPLIJK+Aryan2 Normal",))
    assert legacy_font_share(MOJIBAKE, stats.fonts) > 0.15
    assert route_page(stats, MOJIBAKE) == "legacy_font"
    assert legacy_font_share(MOJIBAKE, ("Times New Roman",)) == 0.0


def test_quality_and_scripts():
    assert dictionary_hit_rate(ENGLISH) > 0.4
    assert dictionary_hit_rate("Featories Bxll 7962 cf ang Pian") < 0.2
    assert devanagari_share("अध्यक्ष महोदय") == 1.0
    assert quality_score(MOJIBAKE, "legacy_font") == 0.0


def test_running_heads_are_stripped_but_body_kept():
    bodies = ["The Bill was moved.", "Members rose to speak.", "Body line about the Bill.",
              "The House agreed.", "Papers were laid."]
    pages = [page("23.02.2015", n, b) for n, b in enumerate(bodies, 1)]
    heads = running_heads(pages)
    cleaned = strip_edges(pages[2], heads)
    assert "Body line about the Bill." in cleaned
    assert "23.02.2015" not in cleaned and "Written Answers" not in cleaned
    assert "CHAITRA" not in cleaned


def test_dehyphenate_and_flatten():
    assert dehyphenate("recom-\nmendation of the\nCommittee") == "recommendation of the\nCommittee"
    assert dehyphenate("Phase-\nIII") == "Phase-\nIII"
    assert flatten_ocr(" Mr.\n Speaker:\n The\n ques-\n tion") == "Mr. Speaker: The question"


def test_nfc_and_soft_hyphen():
    assert nfc("éx­") == "éx"


def test_time_markers_and_adjournments():
    text = "12.37 hrs\nPRESIDENT'S ADDRESS\n13.05 hours\nThe Lok Sabha then adjourned for Lunch."
    assert time_markers(text) == ["12:37", "13:05"]
    assert adjournments(text) == ["The Lok Sabha then adjourned for Lunch."]
    assert time_markers("1 बजे") == []


def test_legacy_spans_are_converted_and_english_kept():
    from atlas.extract.legacy_hindi import convert_line, convert_page

    def fake(text: str) -> str:
        return text.replace("àÉä®ÉÒ", "मेरी").replace("ºÉ®BÉEÉ®", "सरकार")

    line = [("FPYXFU+Times New Roman", "Hon. Speaker: "), ("FPLIJK+Aryan2 Normal", "àÉä®ÉÒ "),
            ("FPBLKU+Aryan2 Bold", "ºÉ®BÉEÉ®")]
    assert convert_line(line, fake) == "Hon. Speaker: मेरी सरकार"
    assert convert_page([line, [("Times New Roman", "12.00 hrs")]], fake).endswith("12.00 hrs")


def test_missing_converter_gives_a_clear_error(tmp_path):
    import pytest

    from atlas.extract.legacy_hindi import ConverterMissing, ExternalConverter

    with pytest.raises(ConverterMissing, match="fetch_indic2unicode"):
        ExternalConverter(tmp_path)


def test_hindi_glyph_repair():
    from atlas.extract.hindi_repair import garble_rate, repair
    from atlas.extract.route import hindi_hit_rate

    garbled = "®ी हòकुम िसंह : ÿĳŌ के िलिखत उ°र लोक सभा पूवाªĹ µयारह बजे म§ राÕůीय"
    fixed = repair(garbled)
    assert fixed == ("श्री हुकुम सिंह : प्रश्नों के लिखित उत्तर लोक सभा पूर्वाह्न ग्यारह बजे "
                     "मैं राष्ट्रीय")
    assert garble_rate(garbled) > 0.5 and garble_rate(fixed) == 0.0
    assert hindi_hit_rate(fixed) > hindi_hit_rate(garbled)
    assert repair("English stays é ® café") == "English stays é ® café"


def test_reocr_text_replaces_the_old_ocr_layer(tmp_path):
    import json

    from atlas.extract.stage import load_reocr

    d = tmp_path / "reocr" / "ls3"
    d.mkdir(parents=True)
    (d / "abc.jsonl").write_text(json.dumps({"page_no": 2, "text": "Mr. Speaker: Order."}) + "\n")
    assert load_reocr(tmp_path, "abc") == {2: "Mr. Speaker: Order."}
    assert load_reocr(tmp_path, "missing") is None
