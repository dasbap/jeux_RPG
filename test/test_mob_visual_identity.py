import json
from pathlib import Path

from jeuxRPG.multiplayer.entity_sprite_art import make_sprite, mob_appearance

ROOT = Path(__file__).resolve().parents[1]


def test_firefly_has_a_luminous_abdomen_and_its_own_animated_silhouette():
    firefly = make_sprite("Luciole", "firefly", "#849545")
    beetle = make_sprite("Scarabée", "beetle", "#849545")
    assert firefly["frames"] != beetle["frames"]
    for frame in firefly["frames"]:
        assert any("7" in row or "f" in row for row in frame[15:20])
    assert len({tuple(frame) for frame in firefly["frames"]}) > 1


def test_firefly_identity_survives_the_sprite_generator():
    families = {"Gobelin": "gobelin_original", "Scarabée": "corps_beetle"}
    body, weapon, _ = mob_appearance(
        "luciole_cuirassee", {"race": "Scarabée"}, families
    )
    assert body == "corps_firefly"
    assert weapon is None


def test_delivered_firefly_and_beetle_have_distinct_editable_sprites():
    catalogues = [
        json.loads((ROOT / directory / "content.json").read_text(encoding="utf-8"))[
            "content"
        ]["sprites"]
        for directory in ("projects/authored", "jeuxRPG/maps")
    ]
    assert catalogues[0] == catalogues[1]
    catalog = catalogues[0]
    firefly = catalog["bindings"]["mob:luciole_cuirassee"]
    beetle = catalog["bindings"]["mob:scarabee_des_pres"]
    assert firefly != beetle
    assert catalog["assets"][firefly]["frames"] != catalog["assets"][beetle]["frames"]
