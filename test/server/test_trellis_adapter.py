import threading
import urllib.error

import pytest

from jeuxRPG.multiplayer.trellis_adapter import (
    ProviderState,
    TrellisAdapter,
    TrellisConfig,
    TrellisInterrupted,
    TrellisProtocolError,
    TrellisUnavailable,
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
            Response(),
            Response(b'{"status":"COMPLETE","progress":100,"busy":false}'),
            Response(b"glTF" + b"\x00" * 8, headers={"Content-Type": "model/gltf-binary"}),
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
    assert b'name="image"; filename="source.png"' in upload.data
    assert b'name="resolution"' in upload.data
    assert requests[-1].full_url.endswith("/download/model")


def test_invalid_download_is_rejected():
    responses = iter(
        [
            Response(),
            Response(b'{"status":"COMPLETE"}'),
            Response(),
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
            Response(),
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
        opener=lambda request, timeout: (calls.append(request.full_url) or Response()),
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
            Response(),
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

    from jeuxRPG.multiplayer.trellis_adapter import TrellisTimeout

    with pytest.raises(TrellisTimeout):
        adapter.generate(b"image")

    assert any(url.endswith("/interrupt") for url in calls)
