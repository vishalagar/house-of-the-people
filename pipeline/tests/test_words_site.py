import pyarrow as pa
import pyarrow.parquet as pq

from atlas.publish import site
from atlas.publish.workspace import WORD_SCHEMA, workspace


def test_words_count_each_language_against_its_own_text(tmp_path, monkeypatch):
    monkeypatch.setattr(site, "MIN_COUNT", 1)
    ws = workspace(tmp_path, 17)
    ws.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist([
        {"word": "water", "sitting_id": "LS17-2020-01-01", "year": "2020", "n_all": 6, "n_gov": 2, "n_opp": 3},
        {"word": "पानी", "sitting_id": "LS17-2020-01-02", "year": "2020", "n_all": 4, "n_gov": 4, "n_opp": 0},
    ], schema=WORD_SCHEMA), ws / "words.parquet")
    head, where = site.words(tmp_path, [{"lok_sabha": 17, "status": "partial"}])
    assert list(head["years"][0]["english"]) == [6, 2, 3]
    assert list(head["years"][0]["hindi"]) == [4, 4, 0]
    assert head["years"][0]["partial"] and head["words"][0] == {"w": "water", "n": [[6, 2, 3]]}
    assert where["sitting_ids"] == ["LS17-2020-01-01", "LS17-2020-01-02"]
