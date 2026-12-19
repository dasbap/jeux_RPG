"""Validate editable chiptune scores and embed their events in the Web Audio client."""

import argparse
import hashlib
import json
import math
import re
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "// BEGIN AUTHORED CHIPTUNE SCORES\n"
END = "// END AUTHORED CHIPTUNE SCORES"
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def pitch(note):
    if note == "R":
        return None
    match = re.fullmatch(r"([A-G])([#b]?)(-?\d+)", note)
    if not match:
        raise ValueError(f"Invalid note: {note}")
    letter, accidental, octave = match.groups()
    result = (int(octave) + 1) * 12 + SEMITONES[letter]
    result += {"": 0, "#": 1, "b": -1}[accidental]
    if not 0 <= result < 128:
        raise ValueError(f"Invalid MIDI pitch: {note}")
    return result


def chord_tones(chord):
    match = re.fullmatch(r"([A-G][#b]?)(m?)", chord)
    if not match:
        raise ValueError(f"Unsupported chord: {chord}")
    root = pitch(match[1] + "3") % 12
    return {root, (root + (3 if match[2] else 4)) % 12, (root + 7) % 12}


def compile_score(score):
    bpm, meter = score["bpm"], score["beats_per_bar"]
    bars = len(score["harmony"])
    phrase = score["phrase_bars"]
    if not math.isfinite(bpm) or not 30 <= bpm <= 150 or meter not in (2, 4):
        raise ValueError("Invalid tempo or meter")
    if not 8 <= bars <= 32 or not 1 <= phrase <= bars or bars % phrase:
        raise ValueError("Incomplete musical phrases")
    if not 1 <= len(score["tracks"]) <= 4:
        raise ValueError("A chiptune score needs one to four tracks")
    events = [[] for _ in range(meter * bars)]
    tracks = []
    for index, track in enumerate(score["tracks"]):
        wave = track["wave"]
        gain, duty = track["gain"], track.get("duty", 0.5)
        if wave not in ("pulse", "triangle") or not 0 < gain <= 0.25:
            raise ValueError("Unsupported waveform or excessive track gain")
        if not 0.05 <= duty <= 0.95 or len(track["bars"]) != bars:
            raise ValueError("Invalid pulse duty or inconsistent bar count")
        tracks.append({"wave": wave, "gain": gain, "duty": duty})
        for bar, text in enumerate(track["bars"]):
            cursor = Fraction(0)
            tones = chord_tones(score["harmony"][bar])
            for token in text.split():
                name, length = token.split(":")
                duration, key = Fraction(length), pitch(name)
                if duration <= 0 or (duration * 480).denominator != 1:
                    raise ValueError(f"Invalid note duration: {token}")
                if key is not None:
                    strong = cursor == 0 or meter == 4 and cursor == 2
                    if (wave == "triangle" or strong) and key % 12 not in tones:
                        raise ValueError(
                            f"Unresolved harmonic accent: {score['id']}, "
                            f"track {index}, bar {bar + 1}, {token}"
                        )
                    position = bar * meter + cursor
                    beat = math.floor(position)
                    if beat >= len(events):
                        raise ValueError("Event outside loop")
                    events[beat].append(
                        [index, float(position - beat), float(duration), key]
                    )
                cursor += duration
            if cursor != meter:
                raise ValueError(
                    f"{score['id']}: bar {bar + 1} has {cursor} beats, expected {meter}"
                )
    if any(
        not any(event[0] == index for beat in events for event in beat)
        for index in range(len(tracks))
    ):
        raise ValueError("Silent track")
    return {
        "title": score["title"],
        "family": score["family"],
        "bpm": bpm,
        "meter": meter,
        "bars": bars,
        "phraseBeats": phrase * meter,
        "roots": [pitch(re.sub(r"m$", "", chord) + "3") for chord in score["harmony"]],
        "tracks": tracks,
        "beats": events,
    }


def compiled_scores(directory):
    scores, digest = {}, hashlib.sha256()
    for path in sorted(directory.glob("*.json")):
        raw = path.read_text(encoding="utf-8").encode("utf-8")
        score = json.loads(raw)
        if score["id"] != path.stem:
            raise ValueError(f"Score ID differs from filename: {path}")
        scores[path.stem] = compile_score(score)
        digest.update(path.name.encode())
        digest.update(raw)
    if not scores:
        raise ValueError("No scores")
    return {"version": 1, "source_sha256": digest.hexdigest(), "scores": scores}


def embed(directory, client, check=False):
    pack = compiled_scores(directory)
    source = client.read_text(encoding="utf-8")
    before, rest = source.split(START, 1)
    _, after = rest.split(END, 1)
    data = (
        "globalThis.RPGChiptuneScores="
        + json.dumps(pack, separators=(",", ":"))
        + ";\n"
    )
    updated = before + START + data + END + after
    if check and source != updated:
        raise ValueError(
            "Music data is stale; run python -m scripts.compile_zone_music"
        )
    if not check:
        client.write_text(updated, encoding="utf-8")
    return len(pack["scores"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    count = embed(
        ROOT / "projects/audio", ROOT / "jeuxRPG/multiplayer/web/audio.js", args.check
    )
    print(f"{count} chiptune scores validated; application build not required.")
