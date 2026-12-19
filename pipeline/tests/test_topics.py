import numpy as np

from atlas.enrich.topics import centroids, nearest


def test_speeches_go_to_the_nearest_topic_or_none():
    v = np.array([[1, 0, 0], [0.9, 0.1, 0], [0, 1, 0], [0.1, 0.9, 0]], dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    ids, mean, cut = centroids(v, np.array([4, 4, 7, 7]))
    assert ids == [4, 7]
    far = np.array([[0, 0, 1]], dtype=np.float32)
    assert nearest(np.vstack([mean, far]), ids, mean, cut) == [4, 7, -1]
