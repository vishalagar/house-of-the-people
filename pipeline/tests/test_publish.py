import csv
from itertools import pairwise
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from atlas.publish.site import compact, ranges
from atlas.publish.workspace import convert_legacy, files_of, loaded, page_files, signature

STATUS = Path(__file__).resolve().parents[2] / "data" / "party_status" / "party_status.csv"


def test_compact_ids_expand_to_the_same_speeches():
    ids = [f"LS16-2014-06-09-abcdef12-{n:04d}" for n in (3, 4, 5, 10)] + ["LS16-2014-06-10-00ff00ff-0001"]
    assert compact(ids) == {"LS16-2014-06-09": "3-5,10", "LS16-2014-06-10": "1"}
    assert ranges([2, 1, 1, 4]) == "1-2,4"


def test_convert_legacy_leaves_english_alone():
    got = convert_legacy("MADAM SPEAKER: gÉÉÒ xÉÉxÉÉ {ÉÉ]ÉÒãÉ\nThe House met", lambda s: "<" + s + ">")
    assert got == "MADAM SPEAKER: <gÉÉÒ xÉÉxÉÉ {ÉÉ]ÉÒãÉ>\nThe House met"


def _pages(path: Path, file_id: str, n: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"sitting_id": "LS13-2000-01-01", "file_id": file_id, "file_name": "a.pdf", "lok_sabha": 13,
            "date": "2000-01-01", "session": "1", "collection": "original", "source_url": "u"}
    pq.write_table(pa.Table.from_pylist([{**meta, "page_no": i, "route": "scan_ocr", "text": "t"}
                                         for i in range(n)]), path)


def test_pages_come_from_merged_files_and_parts_once(tmp_path):
    _pages(tmp_path / "pages" / "ls13_original.parquet", "a", 2)
    before = signature(tmp_path, 13)
    _pages(tmp_path / "pages_parts" / "ls13_original" / "a.parquet", "a", 2)
    _pages(tmp_path / "pages_parts" / "ls13_original" / "b.parquet", "b", 3)
    assert loaded(tmp_path) == [13]
    assert [len(p) for p in files_of(page_files(tmp_path, 13))] == [2, 3]
    assert signature(tmp_path, 13) != before


def test_every_lok_sabha_puts_unlisted_parties_in_opposition():
    rows = list(csv.DictReader(STATUS.open()))
    other = {r["lok_sabha"]: r["side"] for r in rows if r["party"] == "*"}
    assert set(other) == {r["lok_sabha"] for r in rows}
    assert set(other.values()) == {"opposition"}


def test_party_dates_do_not_overlap():
    seen: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for r in csv.DictReader(STATUS.open()):
        seen.setdefault((r["lok_sabha"], r["party"]), []).append((r["from_date"], r["to_date"]))
    for spans in seen.values():
        spans.sort()
        assert all(a[1] < b[0] for a, b in pairwise(spans))


def test_ministers_count_only_while_in_office():
    from atlas.link.cabinet import Post
    from atlas.publish.site import in_office

    held = {"A": [Post("A", "Finance", "CM", "2014-05-26", "2017-09-03", "Lok Sabha", 16)]}
    row = {"cabinet_name": "A", "first": "2014-07-01", "last": "2017-08-01"}
    assert in_office(row, "2014-06-05", held) and not in_office(row, "2018-01-01", held)
    early = {"cabinet_name": None, "first": "1962-04-21", "last": "1964-05-01"}
    assert in_office(early, "1963-01-01", held) and not in_office(early, "1965-01-01", held)
