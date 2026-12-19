"""Topics of English speeches, the same set for every Lok Sabha. No LLM labels: a topic is named
by its top words only.

`fit_topics` runs BERTopic once, on a sample with the same number of speeches from each Lok Sabha,
and keeps each topic's average embedding. `assign_topics` gives every other speech the nearest
topic, or none when it is farther than nearly all the sampled speeches of that topic. New sittings
are therefore assigned without fitting again, and topics stay comparable across eras.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from atlas.aggregate.logodds import STOP
from atlas.aggregate.stage import PROCEDURAL

log = logging.getLogger(__name__)

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MIN_WORDS = 50
MAX_WORDS = 300  # the model reads ~256 tokens; the opening of a speech carries its subject
SAMPLE = 2000  # speeches per Lok Sabha used to find the topics
MIN_TOPIC_SIZE = 40
FAR = 10  # percentile of a topic's sampled similarities below which a speech has no topic
SEED = 42

DOCS_SQL = """
SELECT speech_id, text FROM read_parquet($f)
WHERE language = 'en' AND role IN ('member', 'minister')
  AND word_count >= $min_words AND NOT regexp_matches(text, $procedural, 'i')
ORDER BY {order}
"""


def load_docs(ws: Path, sample: int | None = None) -> list[tuple[str, str]]:
    order = f"hash(speech_id || '{SEED}') LIMIT {int(sample)}" if sample else "speech_id"
    found = duckdb.sql(DOCS_SQL.format(order=order), params={
        "f": str(ws / "speeches_enriched.parquet"), "min_words": MIN_WORDS,
        "procedural": PROCEDURAL}).fetchall()
    return [(sid, " ".join(text.split()[:MAX_WORDS])) for sid, text in found]


def embedder() -> Any:
    import torch
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL,
                               device="mps" if torch.backends.mps.is_available() else "cpu")


def embed(model: Any, texts: list[str]) -> np.ndarray:
    return np.asarray(model.encode(texts, batch_size=64, normalize_embeddings=True,
                                   show_progress_bar=False), dtype=np.float32)


def centroids(vectors: np.ndarray, topics: np.ndarray) -> tuple[list[int], np.ndarray, np.ndarray]:
    """(topic ids, unit centroids, similarity below which a speech is outside the topic)."""
    ids = sorted({int(t) for t in topics if t >= 0})
    mean = np.stack([vectors[topics == t].mean(axis=0) for t in ids])
    mean /= np.linalg.norm(mean, axis=1, keepdims=True)
    cut = np.array([np.percentile(vectors[topics == t] @ c, FAR) for t, c in zip(ids, mean, strict=True)])
    return ids, mean, cut


def nearest(vectors: np.ndarray, ids: list[int], mean: np.ndarray, cut: np.ndarray) -> list[int]:
    """Nearest topic per vector; -1 when it lies outside that topic."""
    sims = vectors @ mean.T
    best = sims.argmax(axis=1)
    return [ids[b] if s[b] >= cut[b] else -1 for b, s in zip(best, sims, strict=True)]


def fit_topics(workspaces: list[Path], out: Path) -> dict[str, int]:
    from bertopic import BERTopic
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer
    from umap import UMAP

    texts = [t for ws in workspaces for _, t in load_docs(ws, SAMPLE)]
    vectors = embed(embedder(), texts)
    model = BERTopic(
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                        random_state=SEED),
        vectorizer_model=CountVectorizer(stop_words=sorted(ENGLISH_STOP_WORDS | STOP), min_df=5,
                                         token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]{2,}\b"),
        min_topic_size=MIN_TOPIC_SIZE, verbose=False)
    found, _ = model.fit_transform(texts, vectors)
    ids, mean, cut = centroids(vectors, np.array(found))
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "centroids.npz", ids=np.array(ids), mean=mean, cut=cut)
    names = [{"topic": t, "words": [w for w, _ in model.get_topic(t)][:10]} for t in ids]
    (out / "topics.json").write_text(json.dumps(names))
    return {"speeches": len(texts), "topics": len(ids)}


def assign_topics(workspaces: list[Path], out: Path) -> dict[str, int]:
    """speech_topics.parquet per Lok Sabha; only speeches not seen before are embedded."""
    saved = np.load(out / "centroids.npz")
    ids, mean, cut = saved["ids"].tolist(), saved["mean"], saved["cut"]
    model, done = None, {}
    for ws in workspaces:
        target, source = ws / "speech_topics.parquet", ws / "speeches_enriched.parquet"
        newest = max(source.stat().st_mtime, (out / "centroids.npz").stat().st_mtime)
        if target.exists() and target.stat().st_mtime > newest:
            continue
        docs = load_docs(ws)
        keys = [hashlib.sha1(t.encode(), usedforsecurity=False).hexdigest()[:16] for _, t in docs]
        cache_file = ws / "embeddings.npz"
        cache = dict(zip(*(np.load(cache_file)[k] for k in ("keys", "vectors")), strict=True)
                     ) if cache_file.exists() else {}
        todo = {k: t for k, (_, t) in zip(keys, docs, strict=True) if k not in cache}
        if todo:
            model = model or embedder()
            cache.update(zip(todo, embed(model, list(todo.values())).astype(np.float16), strict=True))
        vectors = np.stack([cache[k] for k in keys]).astype(np.float32)
        np.savez(cache_file, keys=np.array(keys), vectors=vectors.astype(np.float16))
        topics = nearest(vectors, ids, mean, cut)
        pq.write_table(pa.Table.from_pylist(
            [{"speech_id": s, "topic": t} for (s, _), t in zip(docs, topics, strict=True)]), target)
        done[ws.name] = len(docs)
        log.info("%s: %d speeches, %d with a topic", ws.name, len(docs), sum(t >= 0 for t in topics))
    return done
