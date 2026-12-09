import ast
import inspect
import textwrap

import pytest

from jeuxRPG.multiplayer.p2p_host import P2PHostRuntime
from jeuxRPG.multiplayer.service import GameError, GameService


def _declared_actions():
    method = ast.parse(textwrap.dedent(inspect.getsource(GameService.command))).body[0]
    assignments = {
        target.id: node.value
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    allowed = assignments["allowed"]
    return [ast.literal_eval(key) for key in allowed.keys]


@pytest.mark.parametrize("action", _declared_actions())
def test_p2p_transport_preserves_service_command_rejections(action):
    host = P2PHostRuntime()
    client_id = "parity-client"
    try:
        host.register(
            client_id,
            "Joueur parité",
            "Knight",
            "a" * 64,
        )
        request_id = f"parity-{len(action):02d}-request"
        params = {"__parity_probe__": True}

        with pytest.raises(GameError) as transport_error:
            host.command(client_id, request_id, action, params)

        with pytest.raises(GameError) as service_error:
            host.service.command(
                host._token(client_id),
                request_id,
                action,
                **params,
            )

        assert (
            transport_error.value.code,
            transport_error.value.status,
            str(transport_error.value),
        ) == (
            service_error.value.code,
            service_error.value.status,
            str(service_error.value),
        )
        assert host.db.execute(
            "SELECT COUNT(*) FROM receipts"
        ).fetchone()[0] == 0
    finally:
        host.close()
