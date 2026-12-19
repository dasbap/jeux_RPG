import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeAlias

RandomSource: TypeAlias = Callable[[], float]


@dataclass(frozen=True, slots=True)
class SimulationState:
    session_id: str
    revision: int
    tick: int
    game_time: float
    data: Mapping[str, object]

    def __post_init__(self):
        if not isinstance(self.session_id, str) or not self.session_id:
            raise ValueError("Identifiant de session invalide")
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError("Révision de simulation invalide")
        if type(self.tick) is not int or self.tick < 0:
            raise ValueError("Tick de simulation invalide")
        if (
            type(self.game_time) not in (int, float)
            or not math.isfinite(self.game_time)
            or self.game_time < 0
        ):
            raise ValueError("Horloge de simulation invalide")
        if not isinstance(self.data, Mapping):
            raise ValueError("Données de simulation invalides")


@dataclass(frozen=True, slots=True)
class Command:
    command_id: str
    player_id: str
    action: str
    parameters: Mapping[str, object]

    def __post_init__(self):
        if not all(
            isinstance(value, str) and value
            for value in (self.command_id, self.player_id, self.action)
        ):
            raise ValueError("Identité de commande invalide")
        if not isinstance(self.parameters, Mapping):
            raise ValueError("Paramètres de commande invalides")


@dataclass(frozen=True, slots=True)
class Event:
    event_id: str
    session_id: str
    sequence: int
    tick: int
    event_type: str
    payload: Mapping[str, object]

    def __post_init__(self):
        if not all(
            isinstance(value, str) and value
            for value in (self.event_id, self.session_id, self.event_type)
        ):
            raise ValueError("Identité d'événement invalide")
        if type(self.sequence) is not int or self.sequence < 0:
            raise ValueError("Séquence d'événement invalide")
        if type(self.tick) is not int or self.tick < 0:
            raise ValueError("Tick d'événement invalide")
        if not isinstance(self.payload, Mapping):
            raise ValueError("Charge utile d'événement invalide")


@dataclass(frozen=True, slots=True)
class TickContext:
    tick: int
    game_time: float
    delta: float
    random_source: RandomSource

    def __post_init__(self):
        if type(self.tick) is not int or self.tick < 0:
            raise ValueError("Tick invalide")
        if (
            type(self.game_time) not in (int, float)
            or not math.isfinite(self.game_time)
            or self.game_time < 0
        ):
            raise ValueError("Horloge de tick invalide")
        if (
            type(self.delta) not in (int, float)
            or not math.isfinite(self.delta)
            or self.delta < 0
        ):
            raise ValueError("Delta de tick invalide")
        if not callable(self.random_source):
            raise ValueError("Source aléatoire invalide")


class PersistencePort(Protocol):
    def find_invited_session(
        self, invite_hash: str, scope: str
    ) -> Mapping[str, object] | None: ...

    def count_session_members(self, session_id: str) -> int: ...

    def has_tutorial(self, session_id: str) -> bool: ...

    def find_session_member(
        self, session_id: str, player_id: str
    ) -> Mapping[str, object] | None: ...

    def find_session_opponent(
        self, session_id: str, player_id: str
    ) -> Mapping[str, object] | None: ...

    def count_sessions(self) -> int: ...

    def create_session(
        self,
        session_id: str,
        scope: str,
        owner: str,
        invite_hash: str,
        deadline: float,
        created_at: float,
    ) -> None: ...

    def add_session_member(self, session_id: str, player_id: str, hp: int) -> None: ...

    def increment_session_revision(self, session_id: str) -> None: ...

    def start_session(self, session_id: str, deadline: float) -> None: ...

    def finish_session(
        self, session_id: str, winner: str | None, *, increment_revision: bool = True
    ) -> None: ...

    def update_member_hp(self, session_id: str, player_id: str, hp: int) -> None: ...

    def update_member_ready_at(
        self, session_id: str, player_id: str, ready_at: float
    ) -> None: ...

    def list_session_players(
        self, session_id: str
    ) -> Sequence[Mapping[str, object]]: ...

    def create_tutorial(self, session_id: str, party: Mapping[str, object]) -> None: ...

    def find_active_session(self, player_id: str) -> Mapping[str, object] | None: ...

    def find_member_session(
        self, session_id: str, scope: str, player_id: str
    ) -> Mapping[str, object] | None: ...

    def find_latest_member_session(
        self, player_id: str
    ) -> Mapping[str, object] | None: ...

    def list_session_members(
        self, session_id: str
    ) -> Sequence[Mapping[str, object]]: ...

    def list_session_events(
        self, session_id: str
    ) -> Sequence[Mapping[str, object]]: ...

    def expire_sessions(self, game_time: float) -> Sequence[str]: ...

    def has_active_sessions(self) -> bool: ...

    def load_clock_metadata(self) -> Mapping[str, object]: ...

    def save_clock_metadata(self, **values: int | float) -> None: ...

    def load_game_checkpoint(self) -> float | None: ...

    def save_game_checkpoint(self, game_time: float) -> None: ...

    def list_running_sessions(
        self,
        session_id: str | None = None,
        active_players: Sequence[str] | None = None,
    ) -> Sequence[str]: ...

    def load_state(
        self, session_id: str, game_time: float | None = None
    ) -> SimulationState | None: ...

    def save_state(
        self, state: SimulationState, *, validate: bool = True
    ) -> SimulationState: ...

    def save_transition(
        self,
        state: SimulationState,
        messages: Sequence[str],
        *,
        validate: bool = True,
    ) -> SimulationState: ...

    def append_events(self, session_id: str, events: Sequence[Event]) -> None: ...

    def append_message_event(
        self, session_id: str, game_time: float, message: str
    ) -> Event: ...

    def load_latest_tutorial_for_player(
        self, player_id: str
    ) -> Mapping[str, object] | None: ...

    def save_tutorial_pair(
        self,
        source_session_id: str,
        source_party: Mapping[str, object],
        target_session_id: str,
        target_party: Mapping[str, object],
    ) -> None: ...

    def load_tutorial_data(self, session_id: str) -> Mapping[str, object] | None: ...

    def save_tutorial_data(
        self, session_id: str, party: Mapping[str, object], *, expected_revision: int
    ) -> int: ...
