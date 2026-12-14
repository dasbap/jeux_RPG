"""Verify the shipped recordings and their provenance without audio authoring tools."""

import array
import base64
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path("projects/audio/foley")


def pack():
    text = Path("jeuxRPG/multiplayer/web/audio.js").read_text(encoding="utf-8")
    raw = text.split("globalThis.RPGFoleyData=", 1)[1].split(
        ";\n// END RECORDED FOLEY", 1
    )[0]
    return json.loads(raw)


def test_all_licensed_reference_files_are_present_and_unchanged():
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    assert len(sources) >= 23
    for source in sources.values():
        path = (ROOT / source["file"]).resolve()
        assert path.is_relative_to(ROOT.resolve())
        assert source["license"] == "CC0-1.0"
        assert source["author"] and source["page"].startswith("https://")
        raw = path.read_bytes()
        if source.get("sha256"):
            assert hashlib.sha256(raw).hexdigest() == source["sha256"]
        else:
            digest = hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw
            ).hexdigest()
            assert digest == source["git_blob_sha"]


def test_shipped_effects_match_the_editable_recipes_and_provenance():
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    recipes = json.loads((ROOT / "recipes.json").read_text(encoding="utf-8"))
    data = pack()
    digest = hashlib.sha256(
        json.dumps(
            {"sources": sources, "recipes": recipes},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    assert data["source_sha256"] == digest
    assert set(data["effects"]) == set(recipes)
    assert recipes
    for kind, layers in recipes.items():
        for layer in layers:
            identifier = layer if isinstance(layer, str) else layer["source"]
            assert identifier in sources or identifier in {
                "original:water",
                "original:rumble",
                "original:wingbeat",
            }
            if kind.startswith("stone_"):
                assert identifier not in {
                    "wolf",
                    "boar",
                    "rat_pain",
                    "rat_attack",
                    "bird",
                }


def test_pcm_has_headroom_clean_edges_and_distinct_golem_and_wolf_voices():
    data = pack()
    assert data["rate"] == 22050
    for encoded in data["effects"].values():
        samples = array.array("h", base64.b64decode(encoded, validate=True))
        if sys.byteorder != "little":
            samples.byteswap()
        assert 200 < len(samples) <= data["rate"] * 3
        assert samples[0] == samples[-1] == 0
        assert 100 < max(map(abs, samples)) < 30000
    assert data["effects"]["stone_hit"] != data["effects"]["wolf_hit"]
