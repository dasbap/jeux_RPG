from dataclasses import dataclass

from .simulation_contracts import Command, SimulationState, TickContext


@dataclass(frozen=True, slots=True)
class SimulationTransition:
    state: SimulationState
    messages: tuple[str, ...]


class SimulationEngine:
    @staticmethod
    def _tutorial():
        from . import tutorial

        return tutorial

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
        return self._party(state), self._tutorial()

    @staticmethod
    def _transition(state, context, party, messages, tick):
        next_state = SimulationState(
            session_id=state.session_id,
            revision=state.revision,
            tick=tick,
            game_time=context.game_time,
            data={"party": party},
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
        party = self._party(state)
        tutorial = self._tutorial()
        messages = tutorial.advance(party, context.game_time, context.random_source)
        return self._transition(state, context, party, messages, context.tick)
