import ast
import inspect
import textwrap
from pathlib import Path

from jeuxRPG.multiplayer.service import GameService


def test_phase_0_matrix_covers_every_command_and_declared_parameter():
    source = inspect.getsource(GameService.command)
    method = ast.parse(textwrap.dedent(source)).body[0]
    assignment = next(
        node
        for node in ast.walk(method)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "allowed"
            for target in node.targets
        )
    )
    actions = {}
    for key, value in zip(assignment.value.keys, assignment.value.values, strict=True):
        action = ast.literal_eval(key)
        if (
            isinstance(value, ast.Call)
            and isinstance(value.func, ast.Name)
            and value.func.id == "set"
        ):
            parameters = set()
        else:
            parameters = {ast.literal_eval(item) for item in value.elts}
        actions[action] = parameters

    documentation = (
        Path(__file__).resolve().parents[2] / "docs" / "P2P_HYBRID_AUDIT_CHECKLIST.md"
    ).read_text(encoding="utf-8")
    command_matrix = documentation.split("### B2.1", 1)[1].split("### B3", 1)[0]
    mutation_matrix = documentation.split("### B3", 1)[1].split("## C.", 1)[0]

    for action, parameters in actions.items():
        assert f"`{action}`" in command_matrix
        assert f"`{action}`" in mutation_matrix
        for parameter in parameters - {"session_id", "revision"}:
            assert f"`{parameter}`" in command_matrix
