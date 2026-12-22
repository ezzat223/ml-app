"""Store, fetch and promote model bundles in Nexus raw repositories.

Repositories use the allow_once write policy, so a published version never
changes. metrics.json is uploaded last: its presence marks a complete bundle.
"""

import base64
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

MODEL_NAME = "breast-cancer"
DEV_REPO = "ml-models-dev"
PROD_REPO = "ml-models-prod"
MODEL_FILE = "model.joblib"
METRICS_FILE = "metrics.json"
VERSION_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class RegistryError(Exception):
    pass


class ModelNotFound(RegistryError):
    pass


class ChecksumMismatch(RegistryError):
    pass


class ImmutableVersionError(RegistryError):
    pass


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class NexusModels:
    def __init__(self, base_url: str, user: str, password: str):
        if not base_url.startswith(("http://", "https://")):
            raise ValueError(f"the Nexus URL must start with http:// or https://, got {base_url!r}")
        self._base_url = base_url.rstrip("/")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self._headers = {
            "Authorization": f"Basic {token}",
            # urllib would label uploads as form data, which Nexus then fails to parse.
            "Content-Type": "application/octet-stream",
        }

    def publish(self, repo: str, version: str, bundle_dir: Path) -> str:
        model = (bundle_dir / MODEL_FILE).read_bytes()
        return self._store(repo, version, model, (bundle_dir / METRICS_FILE).read_bytes())

    def fetch(self, repo: str, version: str, out_dir: Path, sha256: str | None = None) -> str:
        """Download a bundle. Nothing is written unless the checksum matches."""
        out_dir.mkdir(parents=True, exist_ok=True)
        model, metrics = self._load(repo, version, sha256)
        for name, data in ((MODEL_FILE, model), (METRICS_FILE, metrics)):
            partial = out_dir / f".{name}.partial"
            partial.write_bytes(data)
            partial.rename(out_dir / name)
        return _sha256(model)

    def promote(self, version: str) -> str:
        """Copy the exact bytes from dev to prod. Safe to repeat after a failure."""
        model, metrics = self._load(DEV_REPO, version)
        return self._store(PROD_REPO, version, model, metrics)

    def _load(self, repo: str, version: str, sha256: str | None = None) -> tuple[bytes, bytes]:
        metrics = self._get(repo, version, METRICS_FILE)
        model = self._get(repo, version, MODEL_FILE)
        if metrics is None or model is None:
            raise ModelNotFound(f"no complete model {version} in {repo}")
        self._verify(version, model, metrics, sha256)
        return model, metrics

    def _store(self, repo: str, version: str, model: bytes, metrics: bytes) -> str:
        sha = self._verify(version, model, metrics)
        self._put_once(repo, version, MODEL_FILE, model)
        self._put_once(repo, version, METRICS_FILE, metrics)
        return sha

    @staticmethod
    def _verify(version: str, model: bytes, metrics: bytes, sha256: str | None = None) -> str:
        actual = _sha256(model)
        recorded = json.loads(metrics).get("model_sha256")
        for expected in (recorded, sha256 or recorded):
            if expected != actual:
                raise ChecksumMismatch(f"model {version}: expected {expected}, got {actual}")
        return actual

    def _put_once(self, repo: str, version: str, name: str, data: bytes) -> None:
        existing = self._get(repo, version, name)
        if existing is None:
            self._request("PUT", repo, version, name, data)
        elif existing != data:
            raise ImmutableVersionError(f"{repo}/{version}/{name} exists with different content")

    def _get(self, repo: str, version: str, name: str) -> bytes | None:
        try:
            return self._request("GET", repo, version, name)
        except ModelNotFound:
            return None

    def _request(
        self, method: str, repo: str, version: str, name: str, data: bytes | None = None
    ) -> bytes:
        if not VERSION_PATTERN.fullmatch(version):
            raise ValueError(f"invalid model version: {version!r}")
        url = f"{self._base_url}/repository/{repo}/{MODEL_NAME}/{version}/{name}"
        request = urllib.request.Request(url, data=data, method=method, headers=self._headers)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise ModelNotFound(f"{repo}/{version}/{name} not found") from error
            reason = error.read(300).decode(errors="replace").strip()
            raise RegistryError(f"{method} {url} returned HTTP {error.code}: {reason}") from error
        except urllib.error.URLError as error:
            raise RegistryError(f"cannot reach {url}: {error.reason}") from error
