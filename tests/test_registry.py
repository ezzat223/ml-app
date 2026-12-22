import hashlib

import pytest

from mlapp.registry import (
    ChecksumMismatch,
    ImmutableVersionError,
    ModelNotFound,
    NexusModels,
    RegistryError,
)

DEV = "/repository/ml-models-dev/breast-cancer/v1/"
PROD = "/repository/ml-models-prod/breast-cancer/v1/"
SHA = hashlib.sha256(b"model-bytes").hexdigest()


def test_publish_uploads_metrics_last(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    assert nexus.uploads == [DEV + "model.joblib", DEV + "metrics.json"]


def test_fetch_returns_verified_bundle(models, bundle, tmp_path):
    models.publish("ml-models-dev", "v1", bundle)
    models.fetch("ml-models-dev", "v1", tmp_path / "out", sha256=SHA)
    assert (tmp_path / "out" / "model.joblib").read_bytes() == b"model-bytes"


def test_promote_copies_identical_bytes(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    assert models.promote("v1") == SHA
    for name in ("model.joblib", "metrics.json"):
        assert nexus.files[PROD + name] == nexus.files[DEV + name]


def test_promote_twice_changes_nothing(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    models.promote("v1")
    before = list(nexus.uploads)
    models.promote("v1")
    assert nexus.uploads == before


def test_promote_resumes_after_partial_copy(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    nexus.files[PROD + "model.joblib"] = b"model-bytes"
    models.promote("v1")
    assert nexus.files[PROD + "metrics.json"] == nexus.files[DEV + "metrics.json"]


def test_promote_rejects_different_existing_bytes(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    nexus.files[PROD + "model.joblib"] = b"something else"
    with pytest.raises(ImmutableVersionError):
        models.promote("v1")
    assert nexus.files[PROD + "model.joblib"] == b"something else"


def test_promote_rejects_model_that_does_not_match_its_metrics(models, nexus, bundle):
    models.publish("ml-models-dev", "v1", bundle)
    nexus.files[DEV + "model.joblib"] = b"tampered"
    with pytest.raises(ChecksumMismatch):
        models.promote("v1")
    assert not any(path.startswith(PROD) for path in nexus.files)


def test_fetch_bad_checksum_leaves_no_file(models, bundle, tmp_path):
    models.publish("ml-models-dev", "v1", bundle)
    with pytest.raises(ChecksumMismatch):
        models.fetch("ml-models-dev", "v1", tmp_path / "out", sha256="0" * 64)
    assert list((tmp_path / "out").iterdir()) == []


def test_promote_unknown_version(models):
    with pytest.raises(ModelNotFound):
        models.promote("v404")


def test_wrong_password_is_reported(url, bundle):
    with pytest.raises(RegistryError, match="401"):
        NexusModels(url, "ci", "wrong").publish("ml-models-dev", "v1", bundle)


@pytest.mark.parametrize("version", ["", "../v1", "a/b", "v1?x"])
def test_unsafe_version_is_rejected(models, version):
    with pytest.raises(ValueError):
        models.promote(version)


def test_error_includes_the_reason_nexus_gives(models, monkeypatch, bundle):
    form = "application/x-www-form-urlencoded"
    monkeypatch.setitem(models._headers, "Content-Type", form)
    with pytest.raises(RegistryError, match="HTTP 400: Unable to parse form content"):
        models.publish("ml-models-dev", "v1", bundle)


@pytest.mark.parametrize("bad", ["file:///etc", "ftp://nexus", "nexus:8081", ""])
def test_only_http_urls_are_accepted(bad):
    with pytest.raises(ValueError, match="http"):
        NexusModels(bad, "ci", "secret")
