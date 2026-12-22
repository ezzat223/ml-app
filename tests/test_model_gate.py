import hashlib
import json

import pytest

from mlapp.gate import check
from mlapp.model import save_bundle, train

GOOD = {"f1": 0.975, "roc_auc": 0.995, "holdout_id": "abc"}


@pytest.fixture(scope="module")
def result():
    return train(42)


def test_training_is_reproducible(result):
    assert train(42).metrics == result.metrics


def test_trained_model_passes_the_gate(result):
    assert check(result.metrics, None).passed


def test_bundle_records_what_was_saved(result, tmp_path):
    sha = save_bundle(result, tmp_path)
    assert sha == hashlib.sha256((tmp_path / "model.joblib").read_bytes()).hexdigest()
    metrics = json.loads((tmp_path / "metrics.json").read_text())
    assert metrics["model_sha256"] == sha
    assert set(metrics) == {
        "f1", "roc_auc", "holdout_id", "sklearn_version", "git_commit", "model_sha256",
    }  # fmt: skip


def test_low_f1_fails():
    assert not check({**GOOD, "f1": 0.94}, None).passed


def test_low_auc_fails():
    assert not check({**GOOD, "roc_auc": 0.97}, None).passed


def test_worse_than_champion_fails():
    assert not check({**GOOD, "f1": 0.960}, {**GOOD, "f1": 0.975}).passed


def test_small_drop_allowed():
    assert check({**GOOD, "f1": 0.970}, {**GOOD, "f1": 0.975}).passed


def test_nan_metric_fails():
    assert not check({**GOOD, "f1": float("nan")}, None).passed


def test_missing_metric_fails():
    assert not check({"f1": 0.99, "holdout_id": "abc"}, None).passed


def test_different_holdout_skips_comparison_with_warning():
    result = check(GOOD, {**GOOD, "f1": 1.0, "holdout_id": "x"})
    assert result.passed and result.warnings
