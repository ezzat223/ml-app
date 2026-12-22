"""Train the model and save it with the evidence the quality gate needs."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import sklearn
from sklearn.datasets import load_breast_cancer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

N_FEATURES = 30


@dataclass(frozen=True)
class TrainResult:
    pipeline: Pipeline
    metrics: dict[str, Any]


def train(seed: int = 42) -> TrainResult:
    features, labels = load_breast_cancer(return_X_y=True)
    x_train, x_test, y_train, y_test = train_test_split(
        features, labels, test_size=0.2, stratify=labels, random_state=seed
    )
    pipeline = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=seed))
    pipeline.fit(x_train, y_train)
    metrics = {
        "f1": float(f1_score(y_test, pipeline.predict(x_test))),
        "roc_auc": float(roc_auc_score(y_test, pipeline.predict_proba(x_test)[:, 1])),
        # Metrics are only comparable between models scored on the same holdout.
        "holdout_id": hashlib.sha256(x_test.tobytes() + y_test.tobytes()).hexdigest()[:16],
        "sklearn_version": sklearn.__version__,
        "git_commit": os.environ.get("GIT_COMMIT", "unknown"),
    }
    return TrainResult(pipeline, metrics)


def save_bundle(result: TrainResult, out_dir: Path) -> str:
    """Write model.joblib and metrics.json; return the model's SHA-256."""
    out_dir.mkdir(parents=True, exist_ok=True)
    model_path = out_dir / "model.joblib"
    joblib.dump(result.pipeline, model_path)
    sha = hashlib.sha256(model_path.read_bytes()).hexdigest()
    metrics = {**result.metrics, "model_sha256": sha}
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return sha
