import random
import time
from copy import deepcopy

from jeuxRPG.multiplayer.browser_solo import SoloGame
from jeuxRPG.multiplayer.command_journal import decode_receipt, encode_receipt
from jeuxRPG.multiplayer.service import GameError
from scripts.repair_solo_save import repair


def adventure():
    game = SoloGame()
    account = game.choose({"action": "create", "name": "Cache", "class_name": "Knight"})
    body = {
        "request_id": "solo-cache-start",
        "action": "tutorial",
        "params": {"field_mode": True},
    }
    result = game.dispatch("/api/commands", body, account["token"])
    return game, account, body, result


def test_solo_stores_acknowledgements_and_still_returns_full_views():
    game, account, body, result = adventure()
    try:
        receipt = game.db.execute(
            "SELECT response FROM receipts WHERE request_id=?", (body["request_id"],)
        ).fetchone()[0]
        assert len(receipt) < 4096
        assert decode_receipt(receipt)["session"]["acknowledged"] is True
        assert result["session"]["tutorial"]["players"]
        replay = game.dispatch("/api/commands", body, account["token"])
        assert replay["session"]["id"] == result["session"]["id"]
        assert replay["session"]["tutorial"]["players"]
        assert game.db.execute("SELECT count(*) FROM tutorials").fetchone()[0] == 1
        try:
            game.dispatch(
                "/api/commands",
                {**body, "params": {"field_mode": False}},
                account["token"],
            )
        except GameError as error:
            assert error.code == "request_conflict"
        else:
            raise AssertionError("Changed parameters must not reuse a request ID")
    finally:
        game.close()


def test_oversized_old_cache_is_compacted_without_losing_live_receipts_or_characters():
    game, account, body, result = adventure()
    try:
        cached = deepcopy(result)
        cached["session"]["tutorial"]["obsolete_catalogue_copy"] = (
            random.Random(42).randbytes(512 * 1024).hex()
        )
        payload = encode_receipt(cached)
        game.db.execute("UPDATE receipts SET response=?", (payload,))
        expires = time.time() + 3600
        for i in range(48):
            key = f"retained-solo-request-{i}"
            game.db.execute(
                "INSERT INTO receipts VALUES(?,?,?,?)",
                (account["characters"][0]["id"], key, "f" * 64, payload),
            )
            game.db.execute(
                "INSERT INTO receipt_expiry VALUES(?,?,?)",
                (account["characters"][0]["id"], key, expires),
            )
        before = [
            tuple(r)
            for r in game.db.execute(
                "SELECT player_id,request_id,fingerprint FROM receipts ORDER BY request_id"
            )
        ]
        original_party = game.db.execute("SELECT data FROM tutorials").fetchone()[0]
        saved = game.db.serialize()
    finally:
        game.close()
    assert len(saved) > 32 * 1024 * 1024
    restored = SoloGame(saved)
    try:
        assert restored.characters() == account
        assert [
            tuple(r)
            for r in restored.db.execute(
                "SELECT player_id,request_id,fingerprint FROM receipts ORDER BY request_id"
            )
        ] == before
        assert (
            restored.db.execute("SELECT data FROM tutorials").fetchone()[0]
            == original_party
        )
        assert len(restored.save()) < 3 * 1024 * 1024
        assert restored.db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert restored.dispatch("/api/commands", body, account["token"])["session"][
            "tutorial"
        ]
        assert restored.db.execute("SELECT count(*) FROM tutorials").fetchone()[0] == 1
    finally:
        restored.close()


def test_repair_writes_a_new_copy_and_never_overwrites_the_original(tmp_path):
    game, account, _, _ = adventure()
    try:
        source = tmp_path / "original.sqlite3"
        raw = game.db.serialize()
        source.write_bytes(raw)
    finally:
        game.close()
    output = tmp_path / "repaired.sqlite3"
    report = repair(source, output)
    assert source.read_bytes() == raw
    assert report["characters"] == len(account["characters"])
    assert report["progress_unchanged"]
    try:
        repair(source, source)
    except ValueError:
        pass
    else:
        raise AssertionError("The input must never be overwritten")


def test_small_unexpired_legacy_responses_are_also_normalized():
    game, _, _, result = adventure()
    try:
        session = {
            key: value
            for key, value in result["session"].items()
            if key in ("id", "state", "revision", "owner", "me")
        }
        old = encode_receipt(
            {
                "session": {**session, "tutorial": {"progress": 3}},
                "invite": "preserved-metadata",
            }
        )
        assert len(old) < 4096
        game.db.execute("UPDATE receipts SET response=?", (old,))
        game.save()
        restored = decode_receipt(
            game.db.execute("SELECT response FROM receipts").fetchone()[0]
        )
        assert restored["session"]["acknowledged"]
        assert restored["invite"] == "preserved-metadata"
    finally:
        game.close()
