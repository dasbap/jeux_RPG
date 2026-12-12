import json
import math

FORMAT = "jeux-rpg-simulation"
VERSION = 1
SCOPE = "backend_only"


def encode_snapshot(session_id, revision, game_time, state):
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("Identifiant de session invalide")
    if type(revision) is not int or revision < 0:
        raise ValueError("Révision de session invalide")
    if (
        type(game_time) not in (int, float)
        or not math.isfinite(game_time)
        or game_time < 0
    ):
        raise ValueError("Horloge de simulation invalide")
    if not isinstance(state, dict):
        raise ValueError("État de simulation invalide")
    envelope = {
        "format": FORMAT,
        "version": VERSION,
        "scope": SCOPE,
        "session_id": session_id,
        "revision": revision,
        "game_time": game_time,
        "state": json.loads(json.dumps(state, allow_nan=False)),
    }
    return json.dumps(
        envelope,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def decode_snapshot(payload, expected_session_id=None):
    try:
        envelope = (
            json.loads(payload)
            if isinstance(payload, str)
            else json.loads(json.dumps(payload, allow_nan=False))
        )
    except (TypeError, ValueError) as error:
        raise ValueError("Snapshot JSON invalide") from error
    if not isinstance(envelope, dict):
        raise ValueError("Enveloppe de snapshot invalide")
    if (
        envelope.get("format") != FORMAT
        or type(envelope.get("version")) is not int
        or envelope.get("version") != VERSION
    ):
        raise ValueError("Format ou version de snapshot non pris en charge")
    if envelope.get("scope") != SCOPE:
        raise ValueError(
            "Un snapshot backend ne peut pas être utilisé comme snapshot pair"
        )
    if (
        expected_session_id is not None
        and envelope.get("session_id") != expected_session_id
    ):
        raise ValueError("Le snapshot appartient à une autre session")
    if (
        not isinstance(envelope.get("session_id"), str)
        or type(envelope.get("revision")) is not int
        or envelope["revision"] < 0
        or type(envelope.get("game_time")) not in (int, float)
        or not math.isfinite(envelope["game_time"])
        or envelope["game_time"] < 0
        or not isinstance(envelope.get("state"), dict)
    ):
        raise ValueError("Métadonnées de snapshot invalides")
    return envelope
