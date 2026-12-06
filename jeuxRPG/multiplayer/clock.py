import math
import time

from .content import DATA


class GameClock:
    ratio = DATA["gameplay"]["rules"]["time"]["game_ratio"]

    def __init__(
        self,
        epoch_wall,
        epoch_game=0.0,
        monotonic=time.monotonic,
        wall=time.time,
        minimum_game=0.0,
    ):
        self._monotonic = monotonic
        self._origin = monotonic()
        self._game = max(
            minimum_game, epoch_game + max(0.0, wall() - epoch_wall) * self.ratio
        )

    def now(self):
        return self._game + max(0.0, self._monotonic() - self._origin) * self.ratio

    def restore(self, game_time):
        if (
            type(game_time) not in (int, float)
            or not math.isfinite(game_time)
            or game_time < 0
        ):
            raise ValueError("Horloge de simulation invalide")
        self._game = game_time
        self._origin = self._monotonic()

    @classmethod
    def real_seconds(cls, game_seconds):
        if not math.isfinite(game_seconds) or game_seconds < 0:
            raise ValueError("Durée invalide")
        return game_seconds / cls.ratio
