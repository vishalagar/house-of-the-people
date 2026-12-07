from atlas.segment.speakers import find_turns
from atlas.segment.speeches import coverage, split_sitting

LS16 = """12.37 hrs
STATEMENTS RE: MACRO-ECONOMY FRAMEWORK
HON. SPEAKER: Item No. 2 – Hon. Minister.
THE MINISTER OF FINANCE, MINISTER OF CORPORATE AFFAIRS AND
MINISTER OF DEFENCE (SHRI ARUN JAITLEY): Madam, I beg to lay on the
Table the following Statements.
SHRI SULTAN AHMED (Uluberia): It is only Rs. 100 crore
which is very meagre.
SECRETARY GENERAL : Madam, I beg to lay.
SOME HON. MEMBERS: Yes.
"""
LS3_OCR = (
    "Oral Answers Sari Lal Bahadur Shastri: There are very clear instructions. "
    "Mr, Speaker: The hon. Member should see. Shri Nambiar: Does it mean that? "
    "for friends like Shri Nambiar! The Minister of Education (Dr. K. L. Shrimali): (a) and (b)."
)
META = {"sitting_id": "LS16-2014-07-10", "file_id": "e1dd1e83aaaa"}


def test_ls16_labels_including_wrapped_minister_title():
    turns = find_turns(LS16)
    assert [t.role for t in turns] == ["chair", "minister", "member", "officer", "interjection"]
    assert turns[1].minister_name == "SHRI ARUN JAITLEY"
    assert turns[2].constituency == "Uluberia"


def test_ocr_inline_labels_with_misreads():
    turns = find_turns(LS3_OCR, inline=True)
    names = [t.speaker_raw for t in turns]
    assert names == ["Sari Lal Bahadur Shastri", "Mr, Speaker", "Shri Nambiar",
                     "The Minister of Education (Dr. K. L. Shrimali)"]
    assert turns[3].minister_name == "Dr. K. L. Shrimali"


def test_prose_with_colon_is_not_a_label():
    assert find_turns("Dr. Shyama Prasad Mukherjee had said, the greatest strength: India") == []


def test_split_sitting_rows_and_front_matter():
    pages = [
        {"page_no": 1, "route": "born_digital", "text": LS16[:180]},
        {"page_no": 2, "route": "born_digital", "text": LS16[180:]},
        {"page_no": 3, "route": "legacy_font", "text": "àÉä®ÉÒ ºÉ®BÉEÉ®"},
    ]
    rows, secs = split_sitting(pages, META)
    assert len(rows) == 5
    assert rows[0]["speech_id"] == "LS16-2014-07-10-e1dd1e83-0001"
    assert rows[0]["debate_title"] == "STATEMENTS RE: MACRO-ECONOMY FRAMEWORK"
    assert rows[1]["text"].startswith("Madam, I beg to lay on the Table")
    assert rows[1]["speaker_norm"] == "arun jaitley"
    assert (rows[1]["page_start"], rows[2]["page_end"]) == (1, 2)
    assert [s["kind"] for s in secs] == ["unattributed"]  # heading after a time line, no label


def test_split_sitting_on_ocr_scan():
    rows, secs = split_sitting([{"page_no": 7, "route": "scan_ocr", "text": LS3_OCR}], META)
    assert [r["role"] for r in rows] == ["member", "chair", "member", "minister"]
    assert rows[0]["debate_title"] is None and rows[0]["language"] == "en"
    assert coverage(rows, secs)["speech"] > 0


WITH_SECTIONS = """HON. SPEAKER: Papers to be laid.
PAPERS LAID ON THE TABLE
THE MINISTER OF FINANCE (SHRI ARUN JAITLEY): I beg to lay on the Table a copy of the Report.
[Placed in Library, See No. LT 1/16/14]
12.05 hrs
SHRI X Y (Patna): Sir, the figures are:
State 2014 2015
Bihar 10 12
Assam 11 13
Kerala 12 14
That is all, Sir.
WRITTEN ANSWERS TO QUESTIONS
SHRI A B: Will the Minister of RAILWAYS be pleased to state:
THE MINISTER OF RAILWAYS (SHRI Z): (a) Yes.
OBITUARY REFERENCES
HON. SPEAKER: Hon. Members, I have to inform the House of the sad demise.
"""


def test_sections_are_split_out_of_speeches():
    rows, secs = split_sitting([{"page_no": 1, "route": "born_digital", "text": WITH_SECTIONS}],
                               META)
    assert [r["speaker_raw"] for r in rows] == ["HON. SPEAKER", "SHRI X Y"]
    assert rows[1]["text"] == "Sir, the figures are: That is all, Sir."
    kinds = [s["kind"] for s in secs]
    assert kinds == ["papers_laid", "table", "written_answers", "obituary"]
    assert "Will the Minister of RAILWAYS" in secs[2]["text"]
    chars = coverage(rows, secs)
    assert chars["speech"] < sum(chars.values())


def test_scanned_written_answers_by_page_head():
    pages = [
        {"page_no": 1, "route": "scan_ocr", "text": "387 Oral Answers Shri Tyagi: May I know?"},
        {"page_no": 2, "route": "scan_ocr",
         "text": "461 Written Answers VAISAKHA 8 102. Shrimati Maimoona Sultan: Will the "
                 "Minister of Education be pleased to state"},
        {"page_no": 3, "route": "scan_ocr", "text": "462 Oral Answers Mr. Speaker: Next."},
    ]
    rows, secs = split_sitting(pages, META)
    assert [r["speaker_raw"] for r in rows] == ["Shri Tyagi", "Mr. Speaker"]
    assert [s["kind"] for s in secs if s["kind"] == "written_answers"] == ["written_answers"]
    assert "Maimoona" in next(s["text"] for s in secs if s["kind"] == "written_answers")


def test_labels_the_first_pilot_missed():
    ocr = ("Shri S. M, Banerjee: May I. An Hon, Member: No. Mr, Chairman: Order. "
           "The Prime Minister and Minister of External Affairs (Shri Jawaharlal Nehru): Sir. "
           "Hafiz Mohammad Ibrahim: Yes.")
    roles = [(t.speaker_raw, t.role) for t in find_turns(ocr, inline=True)]
    assert roles == [
        ("Shri S. M, Banerjee", "member"), ("An Hon, Member", "interjection"),
        ("Mr, Chairman", "chair"),
        ("The Prime Minister and Minister of External Affairs (Shri Jawaharlal Nehru)",
         "minister"),
        ("Hafiz Mohammad Ibrahim", "member"),
    ]
    born = "SHRI KAUSHALENDRA KUMAR RAO\nSINGH: Sir.\nAN HONOURABLE MEMBER: Yes.\nSHIR P. JADHAV: Madam.\n"
    assert [t.speaker_raw for t in find_turns(born)] == [
        "SHRI KAUSHALENDRA KUMAR RAO SINGH", "AN HONOURABLE MEMBER", "SHIR P. JADHAV"]


def test_name_lists_without_colons_are_not_labels():
    assert find_turns("Shri K.H. Muniyappa\nDr. P. Venugopal\n\nSECRETARY GENERAL\nShri Anoop\n") == []


def test_garbled_hindi_chair_and_ocr_digit_initials():
    hindi = "माननीय अPयQ : सदन की कार्यवाही\nमाननीय सभापित : जी\nमाननीय सदस्य : नहीं\n"
    turns = find_turns(hindi)
    assert [t.role for t in turns] == ["chair", "chair"]
    ocr = "Yes. Shri 8. M. Banerjee: Sir. Shri A. §. Saigal: No. Shri D. 0. Sharma: Yes."
    assert [t.speaker_raw for t in find_turns(ocr, inline=True)] == [
        "Shri 8. M. Banerjee", "Shri A. §. Saigal", "Shri D. 0. Sharma"]


def test_asterisk_labels_deputy_chair_and_prose_minister():
    text = ("*SHRI ANIL SHIROLE (Pune): I support.\nSHRI X Y (PUNE): Sir.\n"
            "माननीय उपाध्यक्ष : जी\nHON. CHAIPERSON: Yes.\n"
            "The Minister of State said that the illegal import of crackers\n"
            "SHRI T. RADHAKRISHNAN (VIRUDHUNAGAR): The Indian Fireworks\n")
    turns = find_turns(text)
    assert [t.speaker_raw for t in turns] == [
        "SHRI ANIL SHIROLE", "SHRI X Y", "माननीय उपाध्यक्ष", "HON. CHAIPERSON",
        "SHRI T. RADHAKRISHNAN"]
    assert [t.role for t in turns][2:4] == ["chair", "chair"]


def test_ocr_noise_inside_minister_titles():
    text = ("Yes. The Minister of Steel ang Heavy Industries (Shri C. Subramaniam): Sir. "
            "The Minister of State tn the Ministry of Defence (Shri Raghuramaiah): No. "
            "The Minister of Food has made it clear that this is so (Shri X): not a label")
    names = [t.minister_name for t in find_turns(text, inline=True)]
    assert names == ["Shri C. Subramaniam", "Shri Raghuramaiah"]


def test_squeezed_chair_and_garbled_shrimati():
    turns = find_turns("HON.DEPUTY SPEAKER : You should speak.\nश्रीमिी जयश्रीबेन पटेल : जी\n")
    assert [(t.speaker_raw, t.role) for t in turns] == [
        ("HON.DEPUTY SPEAKER", "chair"), ("श्रीमिी जयश्रीबेन पटेल", "member")]


def test_five_misses_from_the_extract_pilot():
    born = ("DR. RATNA DE (NAG) (HOOGHLY): Madam.\nDR.K. KAMARAJ: Sir.\n"
            "माननीय अÅय± महोदया : जी\nSHRI X (Patna): Yes.\n")
    turns = find_turns(born)
    assert [(t.speaker_raw, t.constituency) for t in turns] == [
        ("DR. RATNA DE (NAG)", "HOOGHLY"), ("DR.K. KAMARAJ", None),
        ("माननीय अÅय± महोदया", None), ("SHRI X", "Patna")]
    assert turns[2].role == "chair"
    ocr = ("next question. Shri Hari Vishnu) Kamath: One hour. "
           "problems? “Shri Cc. Subramaniam: Sorry, Sir.")
    assert [t.speaker_raw for t in find_turns(ocr, inline=True)] == [
        "Shri Hari Vishnu) Kamath", "Shri Cc. Subramaniam"]


def test_hindi_section_headings():
    text = ("माननीय अध्यक्ष : प्रश्न संख्या एक।\nप्रश्नों के लिखित उत्तर\n"
            "श्री क ख : क्या मंत्री यह बताने की कृपा करेंगे\nअपराह्न 12.03 बजे\n"
            "सभा पटल पर रखे गए पत्र\nश्री ग घ : मैं सभा पटल पर रखता हूं।\n"
            "मध्याह्न 12.30 बजे\nश्री च छ : अध्यक्ष जी, मेरा निवेदन है।\n")
    rows, secs = split_sitting([{"page_no": 1, "route": "born_digital", "text": text}], META)
    assert [r["speaker_raw"] for r in rows] == ["माननीय अध्यक्ष", "श्री च छ"]
    assert [s["kind"] for s in secs] == ["written_answers", "papers_laid"]
    scan = [{"page_no": 4, "route": "scan_ocr", "text": "18 1966 लिखित उत्तर श्री क ख : क्या"}]
    assert [s["kind"] for s in split_sitting(scan, META)[1]] == ["written_answers"]


def test_minister_title_with_bracketed_abbreviation():
    text = ("THE MINISTER OF STATE OF THE MINISTRY OF AYURVEDA, YOGA AND NATUROPATHY, UNANI, "
            "SIDDHA AND HOMOEOPATHY (AYUSH) (SHRI SHRIPAD YESSO NAIK): Madam, I beg to lay.\n")
    assert find_turns(text)[0].minister_name == "SHRI SHRIPAD YESSO NAIK"


def test_two_labels_run_together_are_split():
    ocr = "No. Shri D. C. Sharma. Sbrimati Savitri Nigam: What is the position? Shrj Hathi: Yes."
    assert [t.speaker_raw for t in find_turns(ocr, inline=True)] == [
        "Sbrimati Savitri Nigam", "Shrj Hathi"]
