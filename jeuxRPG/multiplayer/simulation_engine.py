from dataclasses import dataclass

from .simulation_contracts import SimulationState, TickContext


@dataclass(frozen=True, slots=True)
class SimulationTransition:
    state: SimulationState
    messages: tuple[str, ...]
    finished: bool | None = None


class SimulationEngine:
    def execute_command(self, state, command, context, error_type):
        if context.game_time < state.game_time:
            raise ValueError("L'horloge de simulation ne peut pas reculer")
        party = state.data.get("party")
        if not isinstance(party, dict):
            raise ValueError("État de groupe de simulation invalide")
        from . import tutorial

        messages, finished = tutorial.execute(
            party,
            command.player_id,
            command.action,
            dict(command.parameters),
            context.game_time,
            error_type,
            context.random_source,
        )
        next_state = SimulationState(
            session_id=state.session_id,
            revision=state.revision,
            tick=state.tick,
            game_time=context.game_time,
            data={"party": party},
        )
        return SimulationTransition(next_state, tuple(messages), finished)

    def advance(self, state: SimulationState, context: TickContext):
        if context.tick != state.tick + 1:
            raise ValueError("Le tick de simulation doit progresser de un")
        if context.game_time < state.game_time:
            raise ValueError("L'horloge de simulation ne peut pas reculer")
        party = state.data.get("party")
        if not isinstance(party, dict):
            raise ValueError("État de groupe de simulation invalide")
        from . import tutorial

        messages = tutorial.advance(party, context.game_time, context.random_source)
        next_state = SimulationState(
            session_id=state.session_id,
            revision=state.revision,
            tick=context.tick,
            game_time=context.game_time,
            data={"party": party},
        )
        return SimulationTransition(next_state, tuple(messages))
