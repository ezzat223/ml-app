import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from mlapp.registry import NexusModels

AUTH = "Basic " + base64.b64encode(b"ci:secret").decode()


class FakeNexus(ThreadingHTTPServer):
    """A raw repository with Nexus's allow_once write policy."""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.files: dict[str, bytes] = {}
        self.uploads: list[str] = []


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers["Authorization"] != AUTH:
            return self._reply(401)
        body = self.server.files.get(self.path)
        return self._reply(404) if body is None else self._reply(200, body)

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers["Authorization"] != AUTH:
            return self._reply(401)
        if self.headers["Content-Type"] == "application/x-www-form-urlencoded":
            # urllib's default. Nexus tries to parse the body as a form and fails on binary data.
            return self._reply(400, b"Unable to parse form content")
        if self.path in self.server.files:
            return self._reply(409)  # what Nexus 3.99 answers
        self.server.files[self.path] = body
        self.server.uploads.append(self.path)
        return self._reply(201)

    def log_message(self, *args):
        pass


@pytest.fixture
def nexus():
    server = FakeNexus()
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def url(nexus):
    return f"http://127.0.0.1:{nexus.server_port}"


@pytest.fixture
def models(url):
    return NexusModels(url, "ci", "secret")


@pytest.fixture
def bundle(tmp_path):
    import hashlib

    directory = tmp_path / "bundle"
    directory.mkdir()
    (directory / "model.joblib").write_bytes(b"model-bytes")
    sha = hashlib.sha256(b"model-bytes").hexdigest()
    metrics = {"f1": 0.98, "roc_auc": 0.99, "holdout_id": "h", "model_sha256": sha}
    (directory / "metrics.json").write_text(json.dumps(metrics))
    return directory
