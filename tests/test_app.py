import pytest
from fastapi.testclient import TestClient

from mlapp.app import create_app, from_env
from mlapp.model import save_bundle, train


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    out = tmp_path_factory.mktemp("model")
    save_bundle(train(42), out)
    return TestClient(create_app(out / "model.joblib", "7-abc1234", "m7-abc1234"))


def test_health(client):
    assert client.get("/healthz").status_code == 200


def test_version_echoes_both_values(client):
    assert client.get("/version").json() == {
        "image_tag": "7-abc1234",
        "model_version": "m7-abc1234",
    }


def test_valid_prediction(client):
    response = client.post("/predict", json={"features": [1.0] * 30})
    assert response.status_code == 200
    assert response.json()["prediction"] in {0, 1}


@pytest.mark.parametrize("features", [[1.0] * 29, [1.0] * 31, ["x"] * 30, []])
def test_wrong_features_are_rejected(client, features):
    assert client.post("/predict", json={"features": features}).status_code == 422


def test_non_finite_feature_is_rejected(client):
    body = '{"features": [' + ",".join(["NaN"] + ["1.0"] * 29) + "]}"
    headers = {"Content-Type": "application/json"}
    assert client.post("/predict", content=body, headers=headers).status_code == 422


def test_missing_model_stops_startup(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_app(tmp_path / "none.joblib", "i", "m")


def test_settings_come_from_environment(tmp_path, monkeypatch):
    save_bundle(train(42), tmp_path)
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "model.joblib"))
    monkeypatch.setenv("IMAGE_TAG", "8-def5678")
    monkeypatch.setenv("MODEL_VERSION", "m8-def5678")
    body = TestClient(from_env()).get("/version").json()
    assert body == {"image_tag": "8-def5678", "model_version": "m8-def5678"}
