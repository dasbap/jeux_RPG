import argparse
import json
import math
import re
import struct
import wave
from array import array
from fractions import Fraction
from pathlib import Path

RATE = 44100
PPQ = 480
SEMITONES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
PROGRAMS = {"pulse": 80, "triangle": 81, "noise": 0}


def pitch(token):
    if token == "R":
        return None
    if token.isdecimal():
        value = int(token)
    else:
        match = re.fullmatch(r"([A-G])([#b]?)(-?\d+)", token)
        if not match:
            raise ValueError(f"Note invalide : {token}")
        letter, accidental, octave = match.groups()
        value = 12 * (int(octave) + 1) + SEMITONES[letter]
        value += {"#": 1, "b": -1, "": 0}[accidental]
    if not 0 <= value < 128:
        raise ValueError(f"Note MIDI hors limites : {token}")
    return value


def read_tracks(score):
    beats = Fraction(str(score["beats_per_bar"]))
    tracks = score["tracks"]
    if not 1 <= len(tracks) <= 4 or not 0 < beats <= 12:
        raise ValueError("Prévoir une à quatre pistes et une mesure de durée positive.")
    bars = len(tracks[0]["bars"])
    if not bars or any(len(track["bars"]) != bars for track in tracks):
        raise ValueError("Les pistes doivent avoir le même nombre de mesures.")
    parsed = []
    for track in tracks:
        kind = track["wave"]
        duty = float(track.get("duty", 0.25))
        gain = float(track.get("gain", 0.2))
        if kind not in PROGRAMS or not 0.05 <= duty <= 0.95 or not 0 < gain <= 1:
            raise ValueError("Forme d’onde, rapport cyclique ou volume invalide.")
        events = []
        for index, bar in enumerate(track["bars"], 1):
            start = (index - 1) * beats
            cursor = start
            for token in bar.split():
                note, length = token.split(":")
                duration = Fraction(length)
                if duration <= 0 or (duration * PPQ).denominator != 1:
                    raise ValueError(f"Durée incompatible avec la grille MIDI : {token}")
                key = pitch(note)
                if key is not None:
                    events.append((cursor, cursor + duration, key))
                cursor += duration
            if cursor != start + beats:
                raise ValueError(f"Mesure {index} : {cursor - start} temps au lieu de {beats}.")
        parsed.append((kind, duty, gain, events))
    if not any(events for _, _, _, events in parsed):
        raise ValueError("La partition est entièrement silencieuse.")
    if sum(kind == "noise" for kind, _, _, _ in parsed) > 1:
        raise ValueError("Utiliser une seule piste de percussion.")
    return beats * bars, parsed


def synthesize(mix, start, end, note, kind, duty, gain):
    length = end - start
    attack = min(round(RATE * 0.012), max(1, length // 4))
    release = min(round(RATE * 0.045), max(1, length // 4))
    frequency = 440 * 2 ** ((note - 69) / 12)
    step = frequency / RATE
    noise = 0x5ACE
    held = 0
    for index in range(length):
        phase = (index * step) % 1
        envelope = min(1, index / attack, (length - 1 - index) / release)
        if kind == "triangle":
            sample = 1 - 4 * abs(phase - 0.5)
        elif kind == "pulse":
            sample = (1 if phase < duty else -1) - (2 * duty - 1)
        else:
            period = {36: 18, 38: 7, 42: 3}.get(note, 8)
            if index % period == 0:
                feedback = (noise ^ (noise >> 1)) & 1
                noise = (noise >> 1) | (feedback << 14)
                held = 1 if noise & 1 else -1
            envelope *= math.exp(-5 * index / length)
            sample = held
        mix[start + index] += gain * envelope * sample


def vlq(value):
    groups = [value & 127]
    while value >= 128:
        value >>= 7
        groups.append((value & 127) | 128)
    return bytes(reversed(groups))


def midi_chunk(data):
    return b"MTrk" + struct.pack(">I", len(data)) + data


def midi_data(tracks, bpm, total_ticks):
    tempo = round(60_000_000 / bpm).to_bytes(3, "big")
    end = bytes.fromhex("ff2f00")
    parts = [midi_chunk(bytes.fromhex("00ff5103") + tempo + vlq(total_ticks) + end)]
    for index, (kind, _, gain, events) in enumerate(tracks):
        channel = 9 if kind == "noise" else index
        data = bytearray([0, 0xC0 | channel, PROGRAMS[kind]]) if channel != 9 else bytearray()
        velocity = min(110, round(45 + 100 * gain))
        cursor = 0
        for start, stop, note in events:
            first = round(start * PPQ)
            last = round(stop * PPQ)
            data.extend(vlq(first - cursor) + bytes([0x90 | channel, note, velocity]))
            data.extend(vlq(last - first) + bytes([0x80 | channel, note, 0]))
            cursor = last
        data.extend(vlq(total_ticks - cursor) + end)
        parts.append(midi_chunk(data))
    return b"MThd" + struct.pack(">IHHH", 6, 1, len(parts), PPQ) + b"".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("score", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    score = json.loads(args.score.read_text(encoding="utf-8"))
    name = score["id"]
    bpm = float(score["bpm"])
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", name) or not 30 <= bpm <= 300:
        raise ValueError("Identifiant ASCII ou tempo invalide.")
    beats, tracks = read_tracks(score)
    duration = float(beats) * 60 / bpm
    scale = 60 * RATE / bpm
    mix = array("f", [0]) * round(float(beats) * scale)
    for kind, duty, gain, events in tracks:
        for start, end, note in events:
            synthesize(mix, round(float(start) * scale), round(float(end) * scale), note, kind, duty, gain)
    peak = max(map(abs, mix))
    if peak == 0:
        raise ValueError("Le rendu est silencieux.")
    level = min(1.5, 0.8 / peak)
    pcm = array("h", (round(sample * level * 32767) for sample in mix))
    if struct.pack("=H", 1) != struct.pack("<H", 1):
        pcm.byteswap()
    args.output.mkdir(parents=True, exist_ok=True)
    with wave.open(str(args.output / f"{name}.wav"), "wb") as result:
        result.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        result.writeframes(pcm.tobytes())
    (args.output / f"{name}.mid").write_bytes(midi_data(tracks, bpm, round(beats * PPQ)))
    print(f"{name} · {duration:.2f} s · crête {peak * level:.3f}")


if __name__ == "__main__":
    main()
