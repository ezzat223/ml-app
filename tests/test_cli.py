import json

import pytest

from mlapp.cli import main


@pytest.fixture
def env(monkeypatch, url):
    monkeypatch.setenv("NEXUS_URL", url)
    monkeypatch.setenv("NEXUS_USER", "ci")
    monkeypatch.setenv("NEXUS_PASSWORD", "secret")


def write(path, **values):
    path.write_text(json.dumps({"f1": 0.98, "roc_auc": 0.99, "holdout_id": "h", **values}))
    return str(path)


def test_train_writes_bundle(tmp_path):
    assert main(["train", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "model.joblib").exists() and (tmp_path / "metrics.json").exists()


def test_gate_passes_good_metrics(tmp_path):
    assert main(["gate", "--metrics", write(tmp_path / "m.json")]) == 0


def test_gate_exits_1_on_failure(tmp_path, capsys):
    assert main(["gate", "--metrics", write(tmp_path / "m.json", f1=0.5)]) == 1
    assert "f1" in capsys.readouterr().out


def test_gate_compares_with_champion(tmp_path):
    champion = write(tmp_path / "c.json", f1=1.0)
    args = ["gate", "--metrics", write(tmp_path / "m.json"), "--champion", champion]
    assert main(args) == 1


def test_publish_promote_fetch(env, bundle, tmp_path):
    publish = ["publish", "--repo", "ml-models-dev", "--version", "v1", "--dir", str(bundle)]
    assert main(publish) == 0
    assert main(["promote", "--version", "v1"]) == 0
    out = tmp_path / "out"
    assert main(["fetch", "--repo", "ml-models-prod", "--version", "v1", "--out", str(out)]) == 0
    assert (out / "model.joblib").read_bytes() == b"model-bytes"


def test_registry_error_exits_1_with_message(env, capsys):
    assert main(["promote", "--version", "nope"]) == 1
    assert "nope" in capsys.readouterr().err
