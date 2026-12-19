"""Recompose licensed recordings and original physical textures for the Web Audio client.

Optional authoring dependencies: numpy and soundfile (also found in .data/audio-tools).
No game build, network access or audio dependencies are needed by the shipped client.
"""

import base64
import hashlib
import json
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".data/audio-tools"))
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

RATE = 22050
START = "// BEGIN RECORDED FOLEY\n"
END = "// END RECORDED FOLEY"


def bandpass(samples, low, high):
    spectrum = np.fft.rfft(samples)
    frequencies = np.fft.rfftfreq(len(samples), 1 / RATE)
    width = max(30, min(low, high / 8))
    mask = np.clip((frequencies - low + width) / width, 0, 1)
    mask *= np.clip((high - frequencies) / max(100, high / 8), 0, 1)
    return np.fft.irfft(spectrum * mask, n=len(samples))


def texture(kind):
    """Original water cavities, stone modes and irregular wing friction."""
    rng = np.random.default_rng(22117)
    time = np.arange(round(RATE * 0.65)) / RATE
    if kind == "water":
        samples = np.zeros(len(time))
        for onset in (0, 0.025, 0.07, 0.13, 0.24, 0.32):
            t = np.maximum(0, time - onset)
            frequency = rng.uniform(280, 1000)
            pulse = np.sin(2 * np.pi * frequency * (0.018 * (1 - np.exp(-t / 0.018))))
            samples += pulse * np.exp(-t * 38) * (time >= onset)
        return samples
    noise = rng.normal(0, 1, len(time))
    if kind == "rumble":
        samples = bandpass(noise, 35, 500)
        for hz in (47, 83, 139):
            samples += 0.13 * np.sin(2 * np.pi * hz * time) * np.exp(-time * 9)
        return samples * np.exp(-time * 5)
    return (
        bandpass(noise, 300, 4500)
        * (0.2 + 0.8 * np.sin(2 * np.pi * 75 * time) ** 8)
        * np.exp(-time * 6)
    )


def compose(directory, output, client):
    provenance = json.loads((directory / "sources.json").read_text(encoding="utf-8"))
    recipes = json.loads((directory / "recipes.json").read_text(encoding="utf-8"))
    recordings = {}
    for key, source in provenance.items():
        path = (directory / source["file"]).resolve()
        if not path.is_relative_to(directory.resolve()):
            raise ValueError(f"Source path escapes the library: {key}")
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        git_blob_sha = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        valid_hash = (
            source.get("sha256") == digest
            if source.get("sha256")
            else source.get("git_blob_sha") == git_blob_sha
        )
        if source.get("license") != "CC0-1.0" or not valid_hash:
            raise ValueError(f"Invalid source licence or hash: {key}")
        samples, rate = sf.read(path, dtype="float64")
        if samples.ndim == 2:
            samples = np.mean(samples, axis=1)
        if samples.ndim != 1 or rate <= 0 or not len(samples):
            raise ValueError(f"Unsupported source format: {key}")
        if rate != RATE:
            count = max(1, round(len(samples) * RATE / rate))
            positions = np.arange(count, dtype="float64") * rate / RATE
            samples = np.interp(positions, np.arange(len(samples)), samples)
        recordings[key] = samples
    fingerprint = hashlib.sha256(
        json.dumps(
            {"sources": provenance, "recipes": recipes},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    pack = {"rate": RATE, "source_sha256": fingerprint, "effects": {}}
    reports = {}
    output.mkdir(parents=True, exist_ok=True)
    for kind, layers in recipes.items():
        mixed = np.zeros(RATE * 4)
        sources = []
        for layer in layers:
            if isinstance(layer, str):
                layer = {"source": layer}
            identifier = layer["source"]
            samples = (
                texture(identifier[9:])
                if identifier.startswith("original:")
                else recordings[identifier].copy()
            )
            start = round(layer.get("start", 0) * RATE)
            stop = (
                start + round(layer["seconds"] * RATE)
                if layer.get("seconds") is not None
                else len(samples)
            )
            samples = samples[start:stop]
            if layer.get("reverse", False):
                samples = samples[::-1]
            samples = bandpass(samples, layer.get("low", 30), layer.get("high", 10000))
            samples = np.interp(
                np.arange(0, len(samples), layer.get("speed", 1.0)),
                np.arange(len(samples)),
                samples,
            )
            samples *= layer.get("gain", 1.0) / max(
                0.001, float(np.max(np.abs(samples)))
            )
            offset = round(layer.get("offset", 0) * RATE)
            count = min(len(samples), len(mixed) - offset)
            mixed[offset : offset + count] += samples[:count]
            sources.append(identifier)
        active = np.flatnonzero(
            np.abs(mixed) > max(0.0001, np.max(np.abs(mixed)) * 0.002)
        )
        if not len(active):
            raise ValueError(f"Silent composition: {kind}")
        # Preserve a natural tail while keeping the effects responsive and compact.
        mixed = mixed[
            max(0, active[0] - 80) : min(len(mixed), active[-1] + 300, round(RATE * 3))
        ]
        mixed -= np.mean(mixed)
        mixed *= 0.66 / max(0.001, float(np.max(np.abs(mixed))))
        fade = min(round(RATE * 0.012), len(mixed) // 4)
        mixed[:fade] *= np.linspace(0, 1, fade)
        mixed[-fade:] *= np.linspace(1, 0, fade)
        pcm = np.rint(mixed * 32767).astype("<i2").tobytes()
        with wave.open(str(output / f"{kind}.wav"), "wb") as stream:
            stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            stream.writeframes(pcm)
        pack["effects"][kind] = base64.b64encode(pcm).decode()
        reports[kind] = {
            "sources": sources,
            "seconds": len(mixed) / RATE,
            "peak": float(np.max(np.abs(mixed))),
            "sha256": hashlib.sha256(pcm).hexdigest(),
        }
    (output / "report.json").write_text(
        json.dumps(reports, indent=2) + "\n", encoding="utf-8"
    )
    text = client.read_text(encoding="utf-8")
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    client.write_text(
        before
        + START
        + "globalThis.RPGFoleyData="
        + json.dumps(pack, separators=(",", ":"))
        + ";\n"
        + END
        + after,
        encoding="utf-8",
    )
    print(
        f"{len(reports)} recomposed effects, {sum(len(pcm) for pcm in pack['effects'].values()):,} base64 bytes; no application build."
    )


if __name__ == "__main__":
    compose(
        ROOT / "projects/audio/foley",
        ROOT / ".data/foley-composed",
        ROOT / "jeuxRPG/multiplayer/web/audio.js",
    )
