from atlas.scrape.eparlib import SittingItem
from atlas.scrape.sampling import allocate, evenly, match_by_date, stratified_sample


def sitting(date: str, session: str, collection: str = "original") -> SittingItem:
    return SittingItem(f"{collection}-{date}", "h", "t", date, 3, session, "x", collection)


def make_ls() -> list[SittingItem]:
    """Session I: 40 sittings in 1962, II: 10 in 1963, III: 2 in 1964."""
    items = [sitting(f"1962-{m:02d}-{d:02d}", "I") for m in (4, 5) for d in range(1, 21)]
    items += [sitting(f"1963-02-{d:02d}", "II") for d in range(1, 11)]
    items += [sitting("1964-03-01", "III"), sitting("1964-03-02", "III")]
    return items[::-1]  # unsorted input


def test_evenly_includes_both_ends():
    assert evenly(list(range(10)), 4) == [0, 3, 6, 9]
    assert evenly([1, 2], 5) == [1, 2]
    assert evenly([], 3) == []


def test_allocate_is_proportional_with_floor_of_one():
    assert allocate([40, 10, 2], 13) == [10, 2, 1]
    assert sum(allocate([40, 10, 2], 7)) == 7
    assert allocate([3, 1], 10) == [3, 1]


def test_stratified_sample_covers_every_session_and_year():
    picked = stratified_sample(make_ls(), 13)
    assert len(picked) == 13
    assert {p.session for p in picked} == {"I", "II", "III"}
    assert {p.date[:4] for p in picked} == {"1962", "1963", "1964"}
    assert picked == sorted(picked, key=lambda p: p.date)
    assert len({p.uuid for p in picked}) == 13


def test_stratified_sample_larger_than_population_returns_all():
    assert len(stratified_sample(make_ls(), 500)) == 52


def test_match_by_date_finds_hindi_twins():
    chosen = [sitting("1963-02-01", "II"), sitting("1963-02-05", "II")]
    hindi = [sitting("1963-02-05", "II", "hindi"), sitting("1963-02-06", "II", "hindi")]
    assert [h.date for h in match_by_date(chosen, hindi)] == ["1963-02-05"]
