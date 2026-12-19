from atlas.enrich.stage import printed_roles


def test_printed_questions_and_answers_are_not_speeches():
    rows = [{"role": r, "text": t} for r, t in (
        ("member", ""), ("member", "W i l l the M in is ter be p leased to s ta te : (a) whe ther"),
        ("minister", "The information is being collected."), ("member", "Sir, my supplementary is"),
        ("minister", "Sir, I have said"), ("minister", "(a) to (c) A statement is laid"),
        ("chair", "Next question."))]
    assert [r["role"] for r in printed_roles(rows)] == [
        "member", "question", "answer", "member", "minister", "answer", "chair"]
