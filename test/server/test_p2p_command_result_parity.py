import ast
import copy
import inspect
import random
import textwrap
from unittest.mock import patch

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError, GameService


class FixedClock:
    def now(self):
        return 0.0


def _declared_commands():
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService._command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    actions = {}
    for key, value in zip(allowed.keys, allowed.values, strict=True):
        action = ast.literal_eval(key)
        actions[action] = (
            {ast.literal_eval(item) for item in value.elts}
            if isinstance(value, ast.Set)
            else set()
        )
    for action in ast.literal_eval(assignments["tactical_actions"]):
        actions[action].add("encounter")
    return actions


def _parameters(action, names, session_id, revision):
    values = {
        "session_id": session_id,
        "revision": revision,
        "encounter": 1,
        "field_mode": False,
        "x": 1,
        "y": 1,
        "quantity": 0,
        "gold": 0,
        "unit_price": 0,
        "expected_cost": -1,
        "path": [],
        "paths": {},
        "units": [],
        "world_context": "invalid-world-context",
    }
    return {name: values.get(name, f"invalid-{name}") for name in names}


def _outcome(call):
    try:
        return ("ok", call())
    except GameError as error:
        return ("error", error.code, error.status, str(error))


def _database_dump(connection):
    return tuple(connection.iterdump())


def _without_bank_permission(value):
    if isinstance(value, dict):
        return {
            key: _without_bank_permission(item)
            for key, item in value.items()
            if key != "bank_permission"
        }
    if isinstance(value, list):
        return [_without_bank_permission(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_without_bank_permission(item) for item in value)
    return value


@pytest.mark.parametrize(
    "action",
    sorted(set(_declared_commands()) - {"create", "join", "tutorial", "bank"}),
)
def test_p2p_command_matches_direct_game_service_for_every_business_command(action):
    actions = _declared_commands()
    host = P2PHostRuntime(clock=FixedClock())
    direct = P2PHostRuntime(clock=FixedClock())
    try:
        host.register(
            "parity-client",
            "Client parité",
            "Knight",
            "a" * 64,
        )
        created = host.command(
            "parity-client",
            "parity-create-tutorial",
            "tutorial",
            {},
        )
        session_id = created["session"]["id"]
        revision = created["session"]["revision"]

        host.db.backup(direct.db)
        direct.clients = copy.deepcopy(host.clients)
        host.service.random_source = random.Random(1729).random
        host.service.random = host.service.random_source
        direct.service.random_source = random.Random(1729).random
        direct.service.random = direct.service.random_source

        params = _parameters(action, actions[action], session_id, revision)
        request_id = f"parity-{action.replace('_', '-')}-0001"
        with patch("time.time", return_value=1_800_000_000):
            p2p = _outcome(
                lambda: host.command("parity-client", request_id, action, params)
            )
            authoritative = _outcome(
                lambda: direct.service.command(
                    direct.clients["parity-client"]["token"],
                    request_id,
                    action,
                    **params,
                )
            )

        assert _without_bank_permission(p2p) == _without_bank_permission(authoritative)
        assert _database_dump(host.db) == _database_dump(direct.db)
    finally:
        host.close()
        direct.close()
