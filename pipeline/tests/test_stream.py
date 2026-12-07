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
