"""The editable musical score and the shipped Web Audio events must agree."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from scripts.compile_zone_music import compile_score, compiled_scores, embed

SCORES = Path("projects/audio")


def test_twelve_complete_original_themes_are_embedded_in_the_client():
    pack = compiled_scores(SCORES)
    assert set(pack["scores"]) == {
        "meadow",
        "forest",
        "village",
        "cave",
        "marsh",
        "mountain",
        "sanctuary",
        "port",
        "coast",
        "ocean",
        "lake",
        "river",
    }
    for score in pack["scores"].values():
        assert score["bars"] == 16
        assert len(score["beats"]) == score["bars"] * score["meter"]
        assert len(score["tracks"]) == 3
        for start in range(0, len(score["beats"]), score["phraseBeats"]):
            phrase = score["beats"][start : start + score["phraseBeats"]]
            assert any(event[0] == 0 for beat in phrase for event in beat)
            assert any(event[0] == 2 for beat in phrase for event in beat)
    melodies = [
        tuple(
            (i, *event[1:])
            for i, beat in enumerate(score["beats"])
            for event in beat
            if event[0] == 0
        )
        for score in pack["scores"].values()
    ]
    assert len(set(melodies)) == 12
    assert embed(SCORES, Path("jeuxRPG/multiplayer/web/audio.js"), check=True) == 12


@pytest.mark.parametrize("defect", ["duration", "bass", "phrase", "silent"])
def test_invalid_or_harmonically_incoherent_scores_are_rejected(defect):
    score = deepcopy(json.loads((SCORES / "meadow.json").read_text(encoding="utf-8")))
    if defect == "duration":
        score["tracks"][0]["bars"][0] = "C5:3"
    elif defect == "bass":
        score["tracks"][2]["bars"][0] = "C#3:4"
    elif defect == "phrase":
        score["phrase_bars"] = 3
    else:
        score["tracks"][0]["bars"] = ["R:4"] * 16
    with pytest.raises(ValueError):
        compile_score(score)


def test_music_fingerprint_is_stable_after_a_windows_checkout(tmp_path):
    for source in SCORES.glob("*.json"):
        text = source.read_text(encoding="utf-8")
        (tmp_path / source.name).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    assert compiled_scores(tmp_path) == compiled_scores(SCORES)
