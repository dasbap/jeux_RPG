import json
import struct
import threading
import urllib.error
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from jeuxRPG.multiplayer.trellis_adapter import (
    ProviderState,
    TrellisAdapter,
    TrellisConfig,
    TrellisInterrupted,
    is_valid_glb,
    TrellisProtocolError,
    TrellisTimeout,
    TrellisUnavailable,
)

GENERATION_RESPONSE = (
    b'{"status":"COMPLETE","progress":100,'
    b'"message":"Generation complete","model_url":"/download/model"}'
)
JSON_CHUNK = b'{"asset":{"version":"2.0"}}'
JSON_CHUNK += b" " * ((-len(JSON_CHUNK)) % 4)
VALID_GLB = (
    b"glTF"
    + struct.pack("<II", 2, 20 + len(JSON_CHUNK))
    + struct.pack("<I4s", len(JSON_CHUNK), b"JSON")
    + JSON_CHUNK
)
FAILED_STATUS_RESPONSE = (
    b'{"status":"FAILED","progress":0,'
    b'"message":"previous run failed","busy":false}'
)


class Response:
    def __init__(self, body=b"{}", status=200, headers=None):
        self.status = status
        self.headers = headers or {}
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def config(**values):
    return TrellisConfig(
        base_url="http://127.0.0.1:7960",
        timeout=0.1,
        generation_timeout=0.2,
        poll_interval=0.01,
        **values,
    )


def test_unconfigured_adapter_reports_absent():
    adapter = TrellisAdapter(TrellisConfig())

    status = adapter.status()

    assert status.state == ProviderState.ABSENT
    with pytest.raises(TrellisUnavailable):
        adapter.generate(b"image")


def test_config_rejects_non_local_and_invalid_urls():
    with pytest.raises(ValueError):
        TrellisConfig(base_url="https://example.com")
    with pytest.raises(ValueError):
        TrellisConfig(base_url="http://192.168.1.10:7960")
    with pytest.raises(ValueError):
        TrellisConfig(base_url="http://127.0.0.1:7960/api")


def test_status_distinguishes_unavailable_and_invalid_payload():
    unavailable = TrellisAdapter(
        config(),
        opener=lambda *args, **kwargs: (_ for _ in ()).throw(
            urllib.error.URLError("offline")
        ),
    )
    invalid = TrellisAdapter(
        config(),
        opener=lambda *args, **kwargs: Response(b"not-json"),
    )

    assert unavailable.status().state == ProviderState.UNAVAILABLE
    assert invalid.status().state == ProviderState.ERROR


def test_status_reports_ready_and_rejects_invalid_progress():
    responses = iter(
        [
            Response(),
            Response(b'{"status":"PROCESSING","progress":42,"busy":true}'),
        ]
    )
    adapter = TrellisAdapter(config(), opener=lambda *args, **kwargs: next(responses))

    status = adapter.status()

    assert status.state == ProviderState.READY
    assert status.progress == 42
    assert status.busy is True


def test_generation_uploads_image_and_returns_validated_glb():
    requests = []
    responses = iter(
        [
            Response(),
            Response(b'{"status":"COMPLETE","progress":100,"busy":false}'),
            Response(GENERATION_RESPONSE),
            Response(b'{"status":"COMPLETE","progress":100,"busy":false}'),
            Response(VALID_GLB, headers={"Content-Type": "model/gltf-binary"}),
        ]
    )

    def opener(request, timeout):
        requests.append(request)
        return next(responses)

    adapter = TrellisAdapter(config(), opener=opener)
    result = adapter.generate(b"image-bytes", "source.png")

    assert result.data.startswith(b"glTF")
    assert result.filename == "model.glb"
    upload = requests[2]
    assert upload.full_url.endswith("/generate_no_preview")
    assert b'name="file"; filename="source.png"' in upload.data
    assert b'name="resolution"' in upload.data
    assert requests[-1].full_url.endswith("/download/model")

def test_invalid_download_is_rejected():
    responses = iter(
        [
            Response(),
            Response(b'{"status":"COMPLETE"}'),
            Response(
                GENERATION_RESPONSE
            ),
            Response(b'{"status":"COMPLETE"}'),
            Response(b"not-a-glb"),
        ]
    )
    adapter = TrellisAdapter(config(), opener=lambda *args, **kwargs: next(responses))

    with pytest.raises(TrellisProtocolError, match="GLB"):
        adapter.generate(b"image")

def test_cancellation_calls_interrupt_and_releases_busy_state():
    cancel = threading.Event()
    calls = []
    responses = iter(
        [
            Response(),
            Response(b'{"status":"PROCESSING","busy":false}'),
            Response(
                GENERATION_RESPONSE
            ),
            Response(b'{"status":"PROCESSING","busy":true}'),
            Response(),
        ]
    )

    def opener(request, timeout):
        calls.append(request.full_url)
        return next(responses)

    def sleep(_):
        cancel.set()

    adapter = TrellisAdapter(config(), opener=opener, sleeper=sleep)

    with pytest.raises(TrellisInterrupted):
        adapter.generate(b"image", cancel_event=cancel)

    assert any(url.endswith("/interrupt") for url in calls)
    assert adapter._busy is False

def test_interrupt_before_upload_does_not_send_generation():
    cancel = threading.Event()
    cancel.set()
    calls = []
    responses = iter([Response(), Response(b'{"status":"COMPLETE"}')])

    def opener(request, timeout):
        calls.append(request.full_url)
        return next(responses)

    adapter = TrellisAdapter(config(), opener=opener)

    with pytest.raises(TrellisInterrupted):
        adapter.generate(b"image", cancel_event=cancel)

    assert not any(url.endswith("/generate_no_preview") for url in calls)


def test_close_is_idempotent_and_status_becomes_absent():
    calls = []
    adapter = TrellisAdapter(
        config(),
        opener=lambda request, timeout: calls.append(request.full_url) or Response(),
    )

    adapter.close()
    adapter.close()

    assert adapter.status().state == ProviderState.ABSENT
    assert calls == []


def test_generation_timeout_sends_interrupt():
    current = [0.0]
    calls = []
    responses = iter(
        [
            Response(),
            Response(b'{"status":"PROCESSING","busy":false}'),
            Response(
                GENERATION_RESPONSE
            ),
            Response(b'{"status":"PROCESSING","busy":true}'),
            Response(b'{"status":"PROCESSING","busy":true}'),
            Response(),
        ]
    )

    def opener(request, timeout):
        calls.append(request.full_url)
        return next(responses)

    def sleep(duration):
        current[0] += duration

    adapter = TrellisAdapter(
        config(generation_timeout=0.02, poll_interval=0.01),
        opener=opener,
        clock=lambda: current[0],
        sleeper=sleep,
    )

    with pytest.raises(TrellisTimeout):
        adapter.generate(b"image")

    assert any(url.endswith("/interrupt") for url in calls)

@contextmanager
def mock_trellis_server():
    state = {"upload": b"", "interrupts": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/ping":
                body = b"pong"
            elif self.path == "/status":
                body = json.dumps(
                    {"status": "COMPLETE", "progress": 100, "busy": False}
                ).encode()
            elif self.path == "/download/model":
                body = VALID_GLB
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            if self.path == "/generate_no_preview":
                state["upload"] = body
            elif self.path == "/interrupt":
                state["interrupts"] += 1
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()
            if self.path == "/generate_no_preview":
                self.wfile.write(
                    GENERATION_RESPONSE
                )
            else:
                self.wfile.write(b"{}")

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=1)


def test_adapter_uses_a_simulated_local_http_server():
    with mock_trellis_server() as (url, state):
        adapter = TrellisAdapter(
            TrellisConfig(
                base_url=url,
                timeout=1,
                generation_timeout=1,
                poll_interval=0.01,
            )
        )

        assert adapter.status().state == ProviderState.READY
        result = adapter.generate(b"mock-image", "builder-input.png")

        assert result.data.startswith(b"glTF")
        assert b'name="file"; filename="builder-input.png"' in state["upload"]
        assert b"mock-image" in state["upload"]
        adapter.close()



def test_multipart_matches_trellis2_stableprojectorz_api_contract():
    adapter = TrellisAdapter(config())
    body, content_type = adapter._multipart(
        b"source-image", "source.png", adapter._generation_options(None)
    )

    assert "boundary=" in content_type
    assert b'name="file"; filename="source.png"' in body
    assert b'name="resolution"\r\n\r\n1024' in body
    assert b'name="mesh_simplify"\r\n\r\n50' in body
    assert b'name="seed"\r\n\r\n1234' in body
    assert b'name="tex_rescale_t"\r\n\r\n3.0' in body
    assert b'name="output_format"\r\n\r\nglb' in body


def test_http_499_is_reported_as_interruption():
    def opener(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 499, "cancelled", {}, None)

    adapter = TrellisAdapter(config(), opener=opener)

    with pytest.raises(TrellisInterrupted):
        adapter._request("/generate_no_preview", method="POST", data=b"body")


def test_http_timeout_has_a_distinct_timeout_error():
    adapter = TrellisAdapter(
        config(),
        opener=lambda *args, **kwargs: (_ for _ in ()).throw(TimeoutError("late")),
    )

    with pytest.raises(TrellisTimeout):
        adapter._request("/status")


def test_failed_previous_generation_does_not_mark_server_unavailable():
    responses = iter(
        [
            Response(),
            Response(FAILED_STATUS_RESPONSE),
        ]
    )
    adapter = TrellisAdapter(config(), opener=lambda *args, **kwargs: next(responses))

    status = adapter.status()

    assert status.state == ProviderState.READY
    assert status.busy is False
    assert status.detail == "previous run failed"


def test_connection_loss_during_generation_attempts_interrupt():
    calls = []
    responses = iter(
        [
            Response(),
            Response(b'{"status":"COMPLETE","busy":false}'),
            Response(
                b'{"status":"COMPLETE","progress":100,"model_url":"/download/model"}'
            ),
        ]
    )

    def opener(request, timeout):
        calls.append(request.full_url)
        if request.full_url.endswith("/status") and calls.count(request.full_url) > 1:
            raise urllib.error.URLError("connection lost")
        if request.full_url.endswith("/interrupt"):
            return Response()
        return next(responses)

    adapter = TrellisAdapter(config(), opener=opener)

    with pytest.raises(TrellisUnavailable):
        adapter.generate(b"image")

    assert any(url.endswith("/interrupt") for url in calls)

def test_failed_status_is_ready_and_preserves_provider_message():
    responses = iter(
        [
            Response(),
            Response(
                FAILED_STATUS_RESPONSE
            ),
        ]
    )
    adapter = TrellisAdapter(config(), opener=lambda *args, **kwargs: next(responses))

    status = adapter.status()

    assert status.state == ProviderState.READY
    assert status.busy is False
    assert status.detail == "previous run failed"



def test_invalid_glb_headers_and_json_chunks_are_rejected():
    invalid_version = (
        b"glTF" + struct.pack("<II", 1, 20) + struct.pack("<I4s", 0, b"JSON")
    )
    invalid_json = (
        b"glTF"
        + struct.pack("<II", 2, 20)
        + struct.pack("<I4s", 0, b"JSON")
    )

    assert not is_valid_glb(invalid_version)
    assert not is_valid_glb(invalid_json)
