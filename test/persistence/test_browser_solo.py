import io
import json
import sqlite3
import zipfile

import pytest

from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer.browser_solo_assets import client_csp, engine_archive
from jeuxRPG.multiplayer.decoration_catalog import catalog
from jeuxRPG.multiplayer.service import GameError


def test_solo_recovers_oversized_database_with_free_pages():
    game = SoloGame()
    try:
        account = game.choose(
            {"action": "create", "name": "Reprise", "class_name": "Knight"}
        )
        game.db.execute("CREATE TABLE obsolete_cache(data BLOB)")
        game.db.execute(
            "INSERT INTO obsolete_cache VALUES(zeroblob(?))", (34 * 1024 * 1024,)
        )
        game.db.execute("DROP TABLE obsolete_cache")
        saved = game.db.serialize()
    finally:
        game.close()
    assert len(saved) > 32 * 1024 * 1024
    restored = SoloGame(saved)
    try:
        assert restored.characters() == account
        assert len(restored.save()) < 32 * 1024 * 1024
        assert restored.db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    finally:
        restored.close()


def test_solo_rejects_database_still_oversized_after_compaction():
    game = SoloGame()
    try:
        game.db.execute("CREATE TABLE retained_data(data BLOB)")
        game.db.execute(
            "INSERT INTO retained_data VALUES(zeroblob(?))", (34 * 1024 * 1024,)
        )
        saved = game.db.serialize()
    finally:
        game.close()
    with pytest.raises(ValueError, match="après compactage"):
        SoloGame(saved)


def test_solo_save_reclaims_free_pages_without_losing_characters():
    game = SoloGame()
    try:
        account = game.choose(
            {"action": "create", "name": "Compact", "class_name": "Mage"}
        )
        game.db.execute("CREATE TABLE obsolete_cache(data BLOB)")
        game.db.execute(
            "INSERT INTO obsolete_cache VALUES(zeroblob(?))", (4 * 1024 * 1024,)
        )
        game.db.execute("DROP TABLE obsolete_cache")
        before = len(game.db.serialize())
        saved = game.save()
        assert len(saved) < before / 2
        assert game.characters() == account
    finally:
        game.close()


@pytest.mark.parametrize("saved", [b"", b"not a database"])
def test_solo_rejects_empty_and_corrupt_imports(saved):
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        SoloGame(saved)


def test_solo_rejects_other_sqlite_files_and_newer_versions():
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE unrelated(value TEXT)")
        unrelated = db.serialize()
    with pytest.raises(ValueError, match="pas une sauvegarde solo"):
        SoloGame(unrelated)
    game = SoloGame()
    try:
        game.db.execute("UPDATE schema_version SET version=999 WHERE id=1")
        future = game.save()
    finally:
        game.close()
    with pytest.raises(RuntimeError, match="Base plus récente"):
        SoloGame(future)


def test_solo_tutorial_survives_local_save():
    game = SoloGame()
    account = game.choose({"action": "create", "name": "Local", "class_name": "Knight"})
    token = account["token"]
    result = game.dispatch(
        "/api/commands",
        {
            "request_id": "solo-tutorial-01",
            "action": "tutorial",
            "params": {"field_mode": True},
        },
        token,
    )
    session_id = result["session"]["id"]
    life = result["session"]["tutorial"]["living_world"]
    assert life["towns"] == []
    assert not life["merchant"].get("stock"), (
        "Remote municipal and caravan stock stays private"
    )
    saved = game.save()
    game.close()
    restored = SoloGame(saved)
    assert restored.characters() == account
    state = restored.dispatch("/api/state", token=token)
    assert state["session"]["id"] == session_id
    assert state["session"]["tutorial"]
    assert state["session"]["tutorial"]["living_world"]["towns"] == life["towns"]
    assert restored.service.world_life is not None
    restored.close()


def test_solo_resumes_world_saved_with_an_unlisted_catalogue(monkeypatch):
    from jeuxRPG.multiplayer import living_world_catalog

    build_catalog = living_world_catalog.build_catalog

    def older_catalog(*args):
        data = build_catalog(*args)
        data["goods"]["old_trade_good"] = {"name": "Ancien bien", "buy": 5, "sell": 2}
        data["towns"].pop("rosee")
        return data

    with monkeypatch.context() as legacy:
        legacy.setattr(living_world_catalog, "build_catalog", older_catalog)
        game = SoloGame()
        account = game.choose(
            {"action": "create", "name": "Migration", "class_name": "Knight"}
        )
        token = account["token"]
        started = game.dispatch(
            "/api/commands",
            {
                "request_id": "migration-start",
                "action": "tutorial",
                "params": {"field_mode": True},
            },
            token,
        )
        key, raw = game.db.execute(
            "SELECT key,value FROM meta WHERE key LIKE 'world_life:%'"
        ).fetchone()
        old_world = json.loads(raw)
        old_world["merchant"]["gold"] = 173
        game.db.execute(
            "UPDATE meta SET value=? WHERE key=?", (json.dumps(old_world), key)
        )
        saved = game.save()
        game.close()

    restored = SoloGame(saved)
    try:
        second = restored.choose(
            {"action": "create", "name": "Nouvel arrivant", "class_name": "Mage"}
        )
        result = restored.dispatch(
            "/api/commands",
            {
                "request_id": "migration-second",
                "action": "tutorial",
                "params": {"field_mode": True},
            },
            second["token"],
        )
        assert result["session"]["id"] != started["session"]["id"]
        restored.choose({"action": "select", "player_id": account["selected"]})
        state = restored.dispatch("/api/state", token=token)
        assert state["session"]["id"] == started["session"]["id"]
        assert restored.characters()["selected"] == account["selected"]
        migrated = json.loads(
            restored.db.execute(
                "SELECT value FROM meta WHERE key=?", (key,)
            ).fetchone()[0]
        )
        assert migrated["catalog"] == restored.service.world_life.simulation.identity
        assert migrated["merchant"]["gold"] == 173
        assert "old_trade_good" not in migrated["merchant"]["stock"]
        assert set(migrated["towns"]) == set(old_world["towns"]) | {"rosee"}
        assert any(event[2:4] == ["economy", "rosee"] for event in migrated["queue"])
    finally:
        restored.close()


def test_solo_separates_characters_and_rejects_online_features():
    game = SoloGame()
    first = game.choose({"action": "create", "name": "Local", "class_name": "Knight"})
    with pytest.raises(GameError, match="déjà"):
        game.choose({"action": "create", "name": "Autre", "class_name": "Knight"})
    result = json.loads(
        game.request(
            {
                "path": "/api/commands",
                "token": first["token"],
                "body": {"action": "join"},
            }
        )
    )
    assert result["body"]["error"] == "online_required"
    assert (
        json.loads(game.request({"path": "/api/state", "token": "online-token"}))[
            "status"
        ]
        == 401
    )
    game.dispatch("/api/account/logout")
    assert game.characters()["selected"] is None
    assert len(game.characters()["characters"]) == 1
    game.close()


def test_solo_archive_contains_engine_without_runtime_secrets():
    with zipfile.ZipFile(io.BytesIO(engine_archive())) as archive:
        names = archive.namelist()
        models = json.loads(archive.read("jeuxRPG/multiplayer/solo_model_catalog.json"))
    assert models == catalog()
    assert "house_medieval" in models
    assert "jeuxRPG/multiplayer/browser_solo.py" in names
    for module in ("living_world", "living_world_catalog", "living_world_service"):
        assert f"jeuxRPG/multiplayer/{module}.py" in names
    assert all(name.endswith((".py", ".json", ".sql")) for name in names)
    assert all(name.startswith("jeuxRPG/") for name in names)
    assert "wasm-unsafe-eval" in client_csp("/solo_worker.js")
    assert "wasm-unsafe-eval" not in client_csp("/")


def test_multiple_solo_characters_keep_separate_adventures_after_reload():
    game = SoloGame()
    first = game.choose({"action": "create", "name": "Premier", "class_name": "Knight"})
    first_token, first_id = first["token"], first["selected"]
    first_session = game.dispatch(
        "/api/commands",
        {
            "request_id": "solo-first-adventure",
            "action": "tutorial",
            "params": {"field_mode": True},
        },
        first_token,
    )["session"]
    row = game.db.execute(
        "SELECT data FROM tutorials WHERE session_id=?", (first_session["id"],)
    ).fetchone()
    party = json.loads(row[0])
    party["gold"][first_id] = 123
    party["inventory"][first_id]["bois"] = 7
    game.db.execute(
        "UPDATE tutorials SET data=? WHERE session_id=?",
        (json.dumps(party), first_session["id"]),
    )
    second = game.choose({"action": "create", "name": "Deuxieme", "class_name": "Mage"})
    second_token, second_id = second["token"], second["selected"]
    second_session = game.dispatch(
        "/api/commands",
        {
            "request_id": "solo-second-adventure",
            "action": "tutorial",
            "params": {"field_mode": True},
        },
        second_token,
    )["session"]
    assert first_session["id"] != second_session["id"]
    assert first_id != second_id
    assert len(second["characters"]) == 2
    with pytest.raises(GameError, match="Choisissez"):
        game.dispatch("/api/state", token=first_token)
    saved = game.save()
    game.close()
    restored = SoloGame(saved)
    try:
        assert len(restored.characters()["characters"]) == 2
        assert restored.characters()["selected"] == second_id
        second_state = restored.dispatch("/api/state", token=second_token)
        assert second_state["session"]["id"] == second_session["id"]
        mage = next(
            p
            for p in second_state["session"]["tutorial"]["players"]
            if p["id"] == second_id
        )
        assert mage["inventory"].get("bois", 0) != 7
        selected = restored.choose({"action": "select", "player_id": first_id})
        state = restored.dispatch("/api/state", token=selected["token"])
        assert state["session"]["id"] == first_session["id"]
        knight = next(
            p for p in state["session"]["tutorial"]["players"] if p["id"] == first_id
        )
        assert knight["inventory"]["bois"] == 7
        assert knight["gold"] == 123
    finally:
        restored.close()


def test_solo_can_delete_one_character_without_affecting_other_adventures():
    game = SoloGame()
    first = game.choose({"action": "create", "name": "Premier", "class_name": "Knight"})
    first_id, first_token = first["selected"], first["token"]
    first_session = game.dispatch(
        "/api/commands",
        {
            "request_id": "solo-delete-first",
            "action": "tutorial",
            "params": {"field_mode": True},
        },
        first_token,
    )["session"]
    second = game.choose({"action": "create", "name": "Second", "class_name": "Mage"})
    second_id, second_token = second["selected"], second["token"]
    second_session = game.dispatch(
        "/api/commands",
        {
            "request_id": "solo-delete-second",
            "action": "tutorial",
            "params": {"field_mode": True},
        },
        second_token,
    )["session"]
    assert len(second["characters"]) == 2

    remaining = game.choose({"action": "delete", "player_id": first_id})
    assert [item["id"] for item in remaining["characters"]] == [second_id]
    assert remaining["selected"] == second_id
    assert remaining["token"] == second_token
    assert (
        game.dispatch("/api/state", token=second_token)["session"]["id"]
        == second_session["id"]
    )
    with pytest.raises(GameError, match="Choisissez"):
        game.dispatch("/api/state", token=first_token)
    assert (
        game.db.execute(
            "SELECT 1 FROM sessions WHERE id=?", (first_session["id"],)
        ).fetchone()
        is None
    )

    empty = game.choose({"action": "delete", "player_id": second_id})
    assert empty["characters"] == []
    assert empty["selected"] is None
    assert empty["token"] == ""
    with pytest.raises(GameError, match="Choisissez"):
        game.dispatch("/api/state", token=second_token)
    game.close()
