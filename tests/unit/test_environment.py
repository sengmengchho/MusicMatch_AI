"""Deterministic smoke tests for the MusicMatch AI environment.

These tests use only synthetic data. They verify library compatibility, not
recommendation quality, and never read the Last.fm dataset.
"""

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml
from implicit.als import AlternatingLeastSquares
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def test_numpy_operations() -> None:
    values = np.array([1, 2, 3, 4], dtype=np.float64)
    assert values.sum() == pytest.approx(10.0)
    assert np.array_equal(values * 2, np.array([2, 4, 6, 8]))


def test_pandas_dataframe() -> None:
    frame = pd.DataFrame({"song": ["a", "b"], "plays": [2, 5]})
    assert frame["plays"].sum() == 7
    assert frame.loc[1, "song"] == "b"


def test_scipy_sparse_matrix() -> None:
    matrix = csr_matrix(np.array([[1, 0, 2], [0, 3, 0]], dtype=np.float32))
    assert matrix.shape == (2, 3)
    assert matrix.nnz == 3
    assert matrix.toarray()[0, 2] == pytest.approx(2.0)


def test_sklearn_cosine_similarity() -> None:
    vectors = np.array([[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    scores = cosine_similarity(vectors)
    assert scores.shape == (3, 3)
    assert scores[0, 1] == pytest.approx(1.0)
    assert scores[0, 2] == pytest.approx(0.0)


def test_sklearn_tfidf() -> None:
    documents = ["rock pop", "rock jazz", "jazz blues"]
    vectorizer = TfidfVectorizer()
    features = vectorizer.fit_transform(documents)
    assert features.shape[0] == 3
    assert features.shape[1] == 4
    assert np.all(np.isfinite(features.toarray()))


def test_pyarrow_parquet_roundtrip(tmp_path) -> None:
    frame = pd.DataFrame({"track_id": ["S1", "S2"], "plays": [1, 2]})
    target = tmp_path / "tracks.parquet"
    table = pa.Table.from_pandas(frame)
    pq.write_table(table, target)
    restored = pq.read_table(target).to_pandas()
    pd.testing.assert_frame_equal(restored, frame)


def test_yaml_configuration_parsing() -> None:
    text = "seed: 42\ntop_k: 10\nmodels: [popularity, item_knn]\n"
    config = yaml.safe_load(text)
    assert config["seed"] == 42
    assert config["top_k"] == 10
    assert config["models"] == ["popularity", "item_knn"]


def test_implicit_als_smoke() -> None:
    # Tiny synthetic user-item counts; no real listening data is used.
    counts = np.array(
        [[3, 0, 1, 0], [0, 2, 0, 1], [1, 0, 2, 0], [0, 1, 0, 2]],
        dtype=np.float32,
    )
    user_items = csr_matrix(counts)
    model = AlternatingLeastSquares(
        factors=4,
        regularization=0.1,
        iterations=2,
        random_state=42,
        use_gpu=False,
    )
    model.fit(user_items, show_progress=False)

    assert model.user_factors.shape == (4, 4)
    assert model.item_factors.shape == (4, 4)

    ids, scores = model.recommend(0, user_items[0], N=2)
    assert len(ids) == 2
    assert all(0 <= int(item_id) < 4 for item_id in ids)
    assert np.all(np.isfinite(scores))
