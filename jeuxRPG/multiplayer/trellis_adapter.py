import json
import mimetypes
import os
import struct
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


def is_valid_glb(data):
    if not isinstance(data, bytes) or len(data) < 20:
        return False
    magic, version, total_length = struct.unpack_from("<4sII", data)
    if magic != b"glTF" or version != 2 or total_length != len(data):
        return False
    offset = 12
    first_chunk = True
    json_found = False
    while offset < total_length:
        if offset + 8 > total_length:
            return False
        chunk_length, chunk_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        if chunk_length % 4 or offset + chunk_length > total_length:
            return False
        chunk = data[offset : offset + chunk_length]
        if first_chunk:
            if chunk_type != b"JSON":
                return False
            try:
                payload = json.loads(chunk.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return False
            if (
                not isinstance(payload, dict)
                or not isinstance(payload.get("asset"), dict)
                or payload["asset"].get("version") != "2.0"
            ):
                return False
            json_found = True
        elif chunk_type == b"JSON":
            return False
        offset += chunk_length
        first_chunk = False
    return json_found and offset == total_length


class ProviderState(StrEnum):
    ABSENT = "absent"
    UNAVAILABLE = "indisponible"
    READY = "prêt"
    ERROR = "erreur"


class TrellisError(RuntimeError):
    pass


class TrellisUnavailable(TrellisError):
    pass


class TrellisTimeout(TrellisError):
    pass


class TrellisInterrupted(TrellisError):
    pass


class TrellisProtocolError(TrellisError):
    pass


@dataclass(frozen=True)
class TrellisStatus:
    state: ProviderState
    detail: str = ""
    progress: float | None = None
    busy: bool = False


@dataclass(frozen=True)
class TrellisResult:
    data: bytes
    filename: str = "model.glb"
    media_type: str = "model/gltf-binary"


@dataclass(frozen=True)
class TrellisConfig:
    base_url: str | None = None
    timeout: float = 15.0
    generation_timeout: float = 900.0
    poll_interval: float = 1.0

    @classmethod
    def from_environment(cls, environment=None):
        if environment is None:
            from dotenv import dotenv_values

            values = {**dotenv_values(), **os.environ}
        else:
            values = environment
        url = values.get("RPG_TRELLIS_URL", "").strip() or None
        return cls(
            base_url=url,
            timeout=float(values.get("RPG_TRELLIS_TIMEOUT", "15")),
            generation_timeout=float(
                values.get("RPG_TRELLIS_GENERATION_TIMEOUT", "900")
            ),
            poll_interval=float(values.get("RPG_TRELLIS_POLL_INTERVAL", "1")),
        )

    def __post_init__(self):
        if self.timeout <= 0 or self.generation_timeout <= 0 or self.poll_interval <= 0:
            raise ValueError("Les délais TRELLIS doivent être strictement positifs")
        if self.base_url is None:
            return
        parsed = urllib.parse.urlsplit(self.base_url)
        if parsed.scheme != "http" or parsed.hostname not in (
            "127.0.0.1",
            "localhost",
            "::1",
        ):
            raise ValueError("TRELLIS doit être configuré sur une adresse HTTP locale")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("URL TRELLIS invalide")
        if parsed.path not in ("", "/"):
            raise ValueError("L'URL TRELLIS ne doit pas contenir de chemin")


class TrellisAdapter:
    _VALID_STATUSES = {"PROCESSING", "PREVIEW_READY", "COMPLETE", "FAILED"}

    def __init__(
        self, config=None, opener=None, clock=time.monotonic, sleeper=time.sleep
    ):
        self.config = config or TrellisConfig.from_environment()
        self._opener = opener or urllib.request.urlopen
        self._clock = clock
        self._sleep = sleeper
        self._lock = threading.RLock()
        self._closed = False
        self._busy = False

    def _url(self, path):
        if self.config.base_url is None:
            raise TrellisUnavailable("Aucune URL TRELLIS locale configurée")
        return self.config.base_url.rstrip("/") + path

    def _request(self, path, method="GET", data=None, headers=None, timeout=None):
        request = urllib.request.Request(
            self._url(path),
            data=data,
            headers=headers or {},
            method=method,
        )
        try:
            response = self._opener(
                request,
                timeout=self.config.timeout if timeout is None else timeout,
            )
            with response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            body = error.read(4096)
            if error.code == 499:
                raise TrellisInterrupted(
                    "Génération TRELLIS interrompue par le serveur"
                ) from error
            raise TrellisProtocolError(
                f"API TRELLIS HTTP {error.code}: {body.decode('utf-8', 'replace')}"
            ) from error
        except TimeoutError as error:
            raise TrellisTimeout(f"Délai HTTP TRELLIS dépassé : {error}") from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, TimeoutError):
                raise TrellisTimeout(f"Délai HTTP TRELLIS dépassé : {error}") from error
            raise TrellisUnavailable(f"API TRELLIS inaccessible : {error}") from error
        except OSError as error:
            raise TrellisUnavailable(f"API TRELLIS inaccessible : {error}") from error

    def _json(self, path):
        status, _, body = self._request(path)
        if status != 200:
            raise TrellisProtocolError(f"Réponse HTTP inattendue : {status}")
        try:
            value = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise TrellisProtocolError("Réponse JSON TRELLIS invalide") from error
        if not isinstance(value, dict):
            raise TrellisProtocolError("La réponse TRELLIS doit être un objet JSON")
        return value

    def status(self):
        with self._lock:
            if self._closed:
                return TrellisStatus(ProviderState.ABSENT, "Adaptateur arrêté")
        if self.config.base_url is None:
            return TrellisStatus(ProviderState.ABSENT, "RPG_TRELLIS_URL non configurée")
        try:
            ping_status, _, _ = self._request("/ping")
            if ping_status != 200:
                return TrellisStatus(
                    ProviderState.UNAVAILABLE, f"Ping HTTP {ping_status}"
                )
            payload = self._json("/status")
            state = payload.get("status")
            if state not in self._VALID_STATUSES:
                raise TrellisProtocolError("État TRELLIS inconnu")
            progress = payload.get("progress")
            if progress is not None and (
                isinstance(progress, bool)
                or not isinstance(progress, (int, float))
                or not 0 <= progress <= 100
            ):
                raise TrellisProtocolError("Progression TRELLIS invalide")
            busy = payload.get("busy", state == "PROCESSING")
            if not isinstance(busy, bool):
                raise TrellisProtocolError("Indicateur busy TRELLIS invalide")
            detail = payload.get("message") or (
                "La dernière génération a échoué" if state == "FAILED" else state
            )
            return TrellisStatus(
                ProviderState.READY,
                detail,
                float(progress) if progress is not None else None,
                busy,
            )
        except TrellisUnavailable as error:
            return TrellisStatus(ProviderState.UNAVAILABLE, str(error))
        except TrellisError as error:
            return TrellisStatus(ProviderState.ERROR, str(error))

    def _multipart(self, image, filename, options):
        boundary = "----JeuxRPG" + uuid.uuid4().hex
        chunks = []

        def field(name, value):
            chunks.extend(
                (
                    f"--{boundary}\r\n".encode(),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
                    str(value).encode("utf-8"),
                    b"\r\n",
                )
            )

        filename = (
            Path(filename).name.replace('"', "_").replace("\r", "_").replace("\n", "_")
        )
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        content_disposition = (
            f'Content-Disposition: form-data; name="file"; '
            f'filename="{Path(filename).name}"\r\n'
        )
        chunks.extend(
            (
                f"--{boundary}\r\n".encode(),
                content_disposition.encode(),
                f"Content-Type: {mime_type}\r\n\r\n".encode(),
                image,
                b"\r\n",
            )
        )
        for name, value in options.items():
            field(name, value)
        chunks.append(f"--{boundary}--\r\n".encode())
        return b"".join(chunks), f"multipart/form-data; boundary={boundary}"

    def _ensure_generation_available(self):
        current = self.status()
        if current.state in (ProviderState.ABSENT, ProviderState.UNAVAILABLE):
            raise TrellisUnavailable(current.detail)
        if current.state == ProviderState.ERROR:
            raise TrellisProtocolError(current.detail)
        if current.busy:
            raise TrellisError("TRELLIS traite déjà une génération")

    def _generation_options(self, options):
        values = {
            "seed": 1234,
            "guidance_scale": 7.5,
            "num_inference_steps": 12,
            "resolution": 1024,
            "mesh_simplify": 50,
            "apply_texture": "true",
            "texture_size": 2048,
            "tex_rescale_t": 3.0,
            "tex_guidance_strength": 1.0,
            "output_format": "glb",
        }
        if options:
            unknown = set(options) - set(values)
            if unknown:
                raise ValueError(
                    f"Options TRELLIS inconnues : {', '.join(sorted(unknown))}"
                )
            values.update(options)
        return values

    def _wait_for_generation(self, cancel_event):
        deadline = self._clock() + self.config.generation_timeout
        while self._clock() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                self.interrupt()
                raise TrellisInterrupted("Génération TRELLIS interrompue")
            if self._closed:
                self.interrupt()
                raise TrellisInterrupted("Adaptateur arrêté pendant la génération")
            payload = self._json("/status")
            state = payload.get("status")
            if state not in self._VALID_STATUSES:
                raise TrellisProtocolError("État TRELLIS inconnu pendant la génération")
            if state == "FAILED":
                raise TrellisProtocolError("TRELLIS signale un échec de génération")
            if state == "COMPLETE":
                return
            self._sleep(self.config.poll_interval)
        raise TrellisTimeout("Délai maximal de génération TRELLIS dépassé")

    def _download_result(self):
        status, headers, result = self._request(
            "/download/model", timeout=self.config.timeout
        )
        if status != 200 or not is_valid_glb(result):
            raise TrellisProtocolError(
                "Le résultat TRELLIS n'est pas un fichier GLB valide"
            )
        disposition = headers.get("Content-Disposition", "")
        filename = (
            disposition.split("filename=", 1)[1].strip().strip('"')
            if "filename=" in disposition
            else "model.glb"
        )
        return TrellisResult(result, filename)

    def generate(self, image, filename="input.png", options=None, cancel_event=None):
        if isinstance(image, (str, Path)):
            image = Path(image).read_bytes()
        if not isinstance(image, bytes) or not image:
            raise ValueError("Une image non vide est nécessaire")
        if len(image) > 25 * 1024 * 1024:
            raise ValueError("L'image dépasse la limite de 25 Mio")
        with self._lock:
            if self._closed:
                raise TrellisUnavailable("Adaptateur arrêté")
            if self._busy:
                raise TrellisError("Une génération TRELLIS est déjà en cours")
            self._busy = True
        try:
            self._ensure_generation_available()
            if cancel_event is not None and cancel_event.is_set():
                raise TrellisInterrupted("Génération annulée avant l'envoi")
            body, content_type = self._multipart(
                image,
                filename,
                self._generation_options(options),
            )
            try:
                response_status, _, response_body = self._request(
                    "/generate_no_preview",
                    method="POST",
                    data=body,
                    headers={"Content-Type": content_type},
                    timeout=self.config.generation_timeout,
                )
            except (TrellisUnavailable, TrellisTimeout):
                self.interrupt()
                raise
            if response_status != 200:
                raise TrellisProtocolError(
                    f"Réponse HTTP inattendue après génération : {response_status}"
                )
            try:
                response_payload = json.loads(response_body)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise TrellisProtocolError(
                    "Réponse JSON de génération TRELLIS invalide"
                ) from error
            if (
                not isinstance(response_payload, dict)
                or response_payload.get("status") != "COMPLETE"
                or response_payload.get("model_url") != "/download/model"
            ):
                raise TrellisProtocolError(
                    "Réponse de génération TRELLIS incomplète ou invalide"
                )
            try:
                self._wait_for_generation(cancel_event)
            except (TrellisUnavailable, TrellisTimeout, TrellisProtocolError):
                self.interrupt()
                raise
            return self._download_result()
        finally:
            with self._lock:
                self._busy = False

    def interrupt(self):
        if self.config.base_url is None:
            return False
        try:
            self._request("/interrupt", method="POST", data=b"", headers={})
            return True
        except TrellisError:
            return False

    def close(self):
        with self._lock:
            if self._closed:
                return
            was_busy = self._busy
            self._closed = True
        if was_busy:
            self.interrupt()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
