"""Topics for LS16 English speeches with BERTopic (pilot). No LLM labels: topics are named by
their top words only. Writes topics.parquet and speech_topics.parquet under data/interim.
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from atlas.aggregate.logodds import STOP
from atlas.aggregate.stage import PROCEDURAL

log = logging.getLogger(__name__)

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # small, runs on CPU
MIN_WORDS = 50
MAX_WORDS = 300  # the model reads ~256 tokens; the opening of a speech carries its subject
MIN_TOPIC_SIZE = 15
SEED = 42

DOCS_SQL = """
SELECT speech_id, sitting_id, text FROM read_parquet($f)
WHERE lok_sabha = 16 AND language = 'en' AND role IN ('member', 'minister')
  AND word_count >= $min_words AND NOT regexp_matches(text, $procedural, 'i')
ORDER BY speech_id
"""


def load_docs(interim: Path) -> list[tuple[str, str, str]]:
    rows = duckdb.sql(DOCS_SQL, params={
        "f": str(interim / "speeches_enriched.parquet"), "min_words": MIN_WORDS,
        "procedural": PROCEDURAL}).fetchall()
    return [(sid, sit, " ".join(text.split()[:MAX_WORDS])) for sid, sit, text in rows]


def run_topics(interim: Path) -> dict[str, int]:
    from bertopic import BERTopic
    from sentence_transformers import SentenceTransformer
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer
    from umap import UMAP

    docs = load_docs(interim)
    texts = [d[2] for d in docs]
    vectorizer = CountVectorizer(stop_words=sorted(ENGLISH_STOP_WORDS | STOP), min_df=3,
                                 token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]{2,}\b")
    model = BERTopic(
        embedding_model=SentenceTransformer(EMBEDDING_MODEL, device="cpu"),
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                        random_state=SEED),
        vectorizer_model=vectorizer, min_topic_size=MIN_TOPIC_SIZE, verbose=False)
    assigned, _ = model.fit_transform(texts)
    speech_rows = [{"speech_id": d[0], "sitting_id": d[1], "topic": int(t)}
                   for d, t in zip(docs, assigned, strict=True)]
    topic_rows = []
    for topic in sorted({int(t) for t in assigned}):
        members = [r for r in speech_rows if r["topic"] == topic]
        words = [w for w, _ in (model.get_topic(topic) or [])][:10]
        topic_rows.append({"lok_sabha": 16, "topic": topic, "size": len(members),
                           "top_words": words, "outlier": topic == -1,
                           "speech_ids": [r["speech_id"] for r in members],
                           "sitting_ids": sorted({r["sitting_id"] for r in members}),
                           "model": EMBEDDING_MODEL})
    pq.write_table(pa.Table.from_pylist(speech_rows), interim / "speech_topics.parquet")
    pq.write_table(pa.Table.from_pylist(topic_rows), interim / "topics.parquet")
    return {"speeches": len(docs), "topics": sum(not t["outlier"] for t in topic_rows),
            "outliers": sum(t["size"] for t in topic_rows if t["outlier"])}
