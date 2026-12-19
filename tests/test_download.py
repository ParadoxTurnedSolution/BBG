"""Model downloads (bbg.download, and SAM 3's from ModelScope) against a local
web server: resuming after a dropped connection, checksums, giving up, and
the Hugging Face fallback."""

import hashlib
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from bbg import download as dl


class Server:
    """Serves `files`; `cut[name] = n` drops the connection after n bytes, once."""

    def __init__(self, files):
        self.files, self.cut, self.requests = files, {}, []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                name = self.path.rsplit("/", 1)[-1]
                outer.requests.append((name, self.headers.get("Range")))
                if name not in outer.files:
                    self.send_error(404)
                    return
                body, start = outer.files[name], 0
                rng = self.headers.get("Range")
                if rng:
                    start = int(rng.split("=")[1].split("-")[0])
                    self.send_response(206)
                    self.send_header("Content-Range", f"bytes {start}-{len(body) - 1}/{len(body)}")
                else:
                    self.send_response(200)
                self.send_header("Content-Length", str(len(body) - start))
                self.end_headers()
                cut = outer.cut.pop(name, None)
                self.wfile.write(body[start:start + cut] if cut is not None else body[start:])
                if cut is not None:
                    self.close_connection = True

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/files/{{name}}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _spec(files):
    return {n: (len(b), hashlib.sha256(b).hexdigest()) for n, b in files.items()}


@pytest.fixture
def files():
    return {"config.json": b'{"a": 1}', "model.safetensors": bytes(range(256)) * 12_000}  # ~3 MB


@pytest.fixture
def server(files, monkeypatch):
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)
    s = Server(files)
    yield s
    s.close()


def test_resumes_after_a_dropped_connection(server, files, tmp_path):
    server.cut["model.safetensors"] = 1_000_000
    seen = []
    out = dl.fetch_all(server.url, _spec(files), tmp_path / "m", progress=lambda d, t: seen.append((d, t)))
    for name, body in files.items():
        assert (out / name).read_bytes() == body
    assert not list(out.glob("*.part"))
    # The second request for the weights asked for the rest, not the whole file.
    assert [r for n, r in server.requests if n == "model.safetensors"] == [None, "bytes=1000000-"]
    assert seen[-1] == (sum(map(len, files.values())),) * 2
    assert dl.is_complete(out, _spec(files))
    # Already there: nothing is fetched again.
    n = len(server.requests)
    dl.fetch_all(server.url, _spec(files), out)
    assert len(server.requests) == n


def test_a_corrupted_file_is_refused(server, files, tmp_path):
    spec = _spec(files)
    spec["model.safetensors"] = (spec["model.safetensors"][0], "0" * 64)
    with pytest.raises(dl.ChecksumError):
        dl.fetch_all(server.url, spec, tmp_path / "m")
    assert not (tmp_path / "m" / "model.safetensors").exists()
    assert not (tmp_path / "m" / "model.safetensors.part").exists()
    assert not dl.is_complete(tmp_path / "m", spec)
    assert sum(n == "model.safetensors" for n, _ in server.requests) == 2  # one retry, then no


def test_a_missing_file_is_not_retried(server, files, tmp_path):
    spec = _spec(files) | {"absent.json": (3, "0" * 64)}
    with pytest.raises(dl.urllib.error.HTTPError):
        dl.fetch_all(server.url, spec, tmp_path / "m")
    assert sum(n == "absent.json" for n, _ in server.requests) == 1


def test_sam3_from_modelscope_then_hugging_face(server, files, tmp_path, monkeypatch):
    from bbg.backends import sam3_torch as m

    monkeypatch.setenv("BBG_MODEL_DIR", str(tmp_path / "sam3"))
    monkeypatch.setattr(m, "MODELSCOPE_URL", server.url)
    monkeypatch.setattr(m, "WEIGHTS", _spec(files))
    assert m.model_source() == m.MODEL_ID and not m.model_dir().exists()

    assert m.download() == str(tmp_path / "sam3")
    assert m.model_cached() and m.model_source() == str(tmp_path / "sam3")

    # ModelScope unreachable: Hugging Face's copy (gated) is the fallback.
    import huggingface_hub

    monkeypatch.setenv("BBG_MODEL_DIR", str(tmp_path / "other"))
    monkeypatch.setattr(m, "MODELSCOPE_URL", "http://127.0.0.1:9/{name}")
    calls = []
    monkeypatch.setattr(huggingface_hub, "snapshot_download",
                        lambda repo, allow_patterns: calls.append(repo) or "hf-cache")
    assert m.download() == "hf-cache" and calls == [m.MODEL_ID]


def test_sam3_weights_list():
    """The files transformers needs from facebook/sam3, not Meta's sam3.pt."""
    from bbg.backends import sam3_torch as m

    assert set(m.WEIGHTS) == {"config.json", "processor_config.json", "special_tokens_map.json",
                              "tokenizer_config.json", "tokenizer.json", "vocab.json", "merges.txt",
                              "model.safetensors"}
    assert all(len(sha) == 64 for _, sha in m.WEIGHTS.values())
    assert m.WEIGHTS["model.safetensors"][0] == 3_439_938_512
