from dataclasses import dataclass
from typing import Protocol

from .simulation_contracts import Command, SimulationState, TickContext


class SimulationRules(Protocol):
    def execute(self, party, player_id, action, params, now, error, random): ...

    def advance(self, party, now, random): ...


@dataclass(frozen=True, slots=True)
class SimulationTransition:
    state: SimulationState
    messages: tuple[str, ...]


def _clone_state_tree(value):
    if isinstance(value, dict):
        return {key: _clone_state_tree(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clone_state_tree(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_clone_state_tree(item) for item in value)
    if isinstance(value, set):
        return {_clone_state_tree(item) for item in value}
    if isinstance(value, frozenset):
        return frozenset(_clone_state_tree(item) for item in value)
    return value


class SimulationEngine:
    def __init__(self, rules: SimulationRules | None = None):
        self.rules = rules

    def _rules(self):
        if self.rules is None:
            from . import tutorial

            self.rules = tutorial
        return self.rules

    @staticmethod
    def _validate_time(state, context):
        if context.game_time < state.game_time:
            raise ValueError("L'horloge de simulation ne peut pas reculer")

    @staticmethod
    def _party(state):
        party = state.data.get("party")
        if not isinstance(party, dict):
            raise ValueError("État de groupe de simulation invalide")
        return party

    def _runtime(self, state, context):
        self._validate_time(state, context)
        return _clone_state_tree(self._party(state)), self._rules()

    @staticmethod
    def _transition(state, context, party, messages, tick):
        data = {
            key: _clone_state_tree(value)
            for key, value in state.data.items()
            if key != "party"
        }
        data["party"] = party
        next_state = SimulationState(
            session_id=state.session_id,
            revision=state.revision,
            tick=tick,
            game_time=context.game_time,
            data=data,
        )
        return SimulationTransition(next_state, tuple(messages))

    def execute_command(
        self,
        state: SimulationState,
        command: Command,
        context: TickContext,
        error_type,
    ):
        party, tutorial = self._runtime(state, context)
        if context.tick != state.tick:
            raise ValueError("Le tick de commande doit correspondre à l'état courant")
        messages, _ = tutorial.execute(
            party,
            command.player_id,
            command.action,
            dict(command.parameters),
            context.game_time,
            error_type,
            context.random_source,
        )
        return self._transition(state, context, party, messages, state.tick)

    def advance(self, state: SimulationState, context: TickContext):
        if context.tick != state.tick + 1:
            raise ValueError("Le tick de simulation doit progresser de un")
        self._validate_time(state, context)
        party = _clone_state_tree(self._party(state))
        tutorial = self._rules()
        messages = tutorial.advance(party, context.game_time, context.random_source)
        return self._transition(state, context, party, messages, context.tick)
