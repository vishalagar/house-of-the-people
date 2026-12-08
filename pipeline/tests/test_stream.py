import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from atlas.scrape.stream import Budget, BudgetError, dir_bytes, done_files, merge_parts, parts_dir


def _part(path, file_id, pages):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(
        [{"file_id": file_id, "page_no": i, "text": "x"} for i in range(pages)]), path)


def test_merge_parts_keeps_existing_rows_and_removes_parts(tmp_path):
    _part(tmp_path / "pages" / "ls16_original.parquet", "old", 2)
    _part(parts_dir(tmp_path, 16, "original") / "new.parquet", "new", 3)
    assert done_files(tmp_path, 16, "original") == {"old", "new"}
    assert merge_parts(tmp_path, 16, "original") == 1
    table = pq.read_table(tmp_path / "pages" / "ls16_original.parquet")
    assert table.num_rows == 5
    assert not list(parts_dir(tmp_path, 16, "original").glob("*.parquet"))
    assert done_files(tmp_path, 16, "original") == {"old", "new"}


def test_dir_bytes_counts_hardlinks_once(tmp_path):
    a = tmp_path / "a.bin"
    a.write_bytes(b"x" * 10000)
    one = dir_bytes(tmp_path)
    (tmp_path / "b.bin").hardlink_to(a)
    assert dir_bytes(tmp_path) == one
    (tmp_path / "c.bin").write_bytes(b"y" * 10000)
    assert dir_bytes(tmp_path) > one


def test_budget_stops_at_cap(tmp_path):
    (tmp_path / "f.bin").write_bytes(b"z" * 8192)
    with pytest.raises(BudgetError, match="cap"):
        Budget(tmp_path, cap_gb=0.000001, min_free_gb=0).check(0)
    with pytest.raises(BudgetError, match="free"):
        Budget(tmp_path, cap_gb=1e9, min_free_gb=1e9).check(0)
    Budget(tmp_path, cap_gb=1e9, min_free_gb=0).check(10)


def test_inside_refuses_escape(tmp_path):
    from atlas.scrape.stream import inside
    assert inside(tmp_path, "a.parquet") == tmp_path / "a.parquet"
    with pytest.raises(ValueError):
        inside(tmp_path, "../x.parquet")


def test_run_items_extracts_every_sitting_in_order(monkeypatch, tmp_path):
    from collections import Counter
    from types import SimpleNamespace

    from atlas.scrape import stream

    seen = []
    monkeypatch.setattr(stream, "fetch_item", lambda c, item, r, b, d: ([item.date], Counter(bytes=1)))
    monkeypatch.setattr(stream, "extract_fetched", lambda f, i, c: seen.extend(f) or Counter(files=1))
    items = [SimpleNamespace(date=f"2020-01-0{k}", lok_sabha=17, collection="original") for k in range(1, 8)]
    total = Counter()
    stream._run_items(None, items, tmp_path, tmp_path, None, set(), None, 2, total)
    assert seen == [i.date for i in items]
    assert total == Counter(bytes=7, files=7)


def test_stream_ls_refuses_more_than_two_workers(tmp_path):
    from atlas.scrape.stream import stream_ls
    with pytest.raises(ValueError):
        stream_ls(None, tmp_path, tmp_path, 17, "original", "2000-01-01", None, None, workers=3)


def test_stratified_sample_spreads_by_year_and_is_stable():
    from types import SimpleNamespace

    from atlas.scrape.stream import stratified_sample
    items = [SimpleNamespace(date=f"{y}-01-{d:02d}", uuid=f"{y}{d}") for y in (2001, 2002) for d in range(1, 21)]
    items += [SimpleNamespace(date=f"2003-01-{d:02d}", uuid=f"3{d}") for d in range(1, 11)]
    got = stratified_sample(items, 10, seed="x")
    years = sorted(i.date[:4] for i in got)
    assert len(got) == 10
    assert years.count("2001") == 4 and years.count("2002") == 4 and years.count("2003") == 2
    assert [i.uuid for i in got] == [i.uuid for i in stratified_sample(items, 10, seed="x")]
    assert len(stratified_sample(items, 100, seed="x")) == len(items)


def test_merge_parts_drops_truncated_part(tmp_path):
    _part(parts_dir(tmp_path, 18, "original") / "ok.parquet", "ok", 2)
    bad = parts_dir(tmp_path, 18, "original") / "bad.parquet"
    bad.write_bytes(b"PAR1 truncated")
    assert merge_parts(tmp_path, 18, "original") == 1
    assert pq.read_table(tmp_path / "pages" / "ls18_original.parquet").num_rows == 2
    assert not bad.exists()
