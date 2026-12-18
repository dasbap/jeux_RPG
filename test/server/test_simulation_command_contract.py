import inspect

import pytest

from jeuxRPG.multiplayer.service import GameError, GameService


class FixedClock:
    def now(self):
        return 0.0


@pytest.fixture
def service(tmp_path):
    instance = GameService(tmp_path / "command-contract.sqlite3", clock=FixedClock())
    yield instance
    instance.close()


def test_command_contract_accepts_positional_mapping_and_keyword_parameters(service):
    first = service.register("Contract first", "Knight")["token"]
    second = service.register("Contract second", "Mage")["token"]

    created = service.command(first, "contract-create-001", "create")
    assert created["session"]["state"] == "lobby"

    joined = service.command(
        second,
        "contract-join-001",
        "join",
        invite=created["invite"],
    )
    assert joined["session"]["id"] == created["session"]["id"]

    started = service.command(
        first,
        "contract-start-001",
        "start",
        {
            "session_id": joined["session"]["id"],
            "revision": joined["session"]["revision"],
        },
    )
    assert started["session"]["state"] == "running"


def test_command_contract_rejects_ambiguous_and_invalid_parameter_mappings(service):
    token = service.register("Contract invalid", "Knight")["token"]

    with pytest.raises(GameError) as ambiguous:
        service.command(
            token,
            "contract-ambiguous-001",
            "create",
            {},
            extra=True,
        )
    assert ambiguous.value.code == "invalid_command"

    with pytest.raises(GameError) as invalid:
        service.command(token, "contract-invalid-001", "create", [])
    assert invalid.value.code == "invalid_command"

    with pytest.raises(GameError) as invalid_request:
        service.command(token, "bad", "create")
    assert invalid_request.value.code == "invalid_request"


def test_command_contract_keeps_transport_flags_out_of_untrusted_parameters(service):
    token = service.register("Contract flags", "Knight")["token"]

    for parameter in ("compact", "_compact"):
        with pytest.raises(GameError) as rejected:
            service.command(
                token,
                f"contract-{parameter}-001",
                "create",
                **{parameter: True},
            )
        assert rejected.value.code == "invalid_command"

    compact = service.command_compact(
        token,
        "contract-compact-001",
        "create",
        {},
        compact=True,
    )
    assert compact["session"]["state"] == "lobby"


def test_command_public_signatures_are_explicit_and_stable():
    command = inspect.signature(GameService.command)
    compact = inspect.signature(GameService.command_compact)

    assert tuple(command.parameters) == (
        "self",
        "token",
        "request_id",
        "action",
        "params",
        "parameters",
    )
    assert command.parameters["token"].kind is inspect.Parameter.POSITIONAL_ONLY
    assert command.parameters["params"].kind is inspect.Parameter.POSITIONAL_ONLY
    assert command.parameters["parameters"].kind is inspect.Parameter.VAR_KEYWORD

    assert tuple(compact.parameters) == (
        "self",
        "token",
        "request_id",
        "action",
        "params",
        "compact",
        "parameters",
    )
    assert compact.parameters["compact"].kind is inspect.Parameter.KEYWORD_ONLY
