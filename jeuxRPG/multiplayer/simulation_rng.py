import hashlib


class SimulationRNG:
    VERSION = 1
    ALGORITHM = "splitmix64"
    MASK = (1 << 64) - 1
    GAMMA = 0x9E3779B97F4A7C15

    def __init__(self, state):
        if type(state) is not int or not 0 <= state <= self.MASK:
            raise ValueError("État RNG invalide")
        self.state = state

    @classmethod
    def from_state(cls, state, session_id):
        if state is not None:
            if (
                not isinstance(state, dict)
                or type(state.get("version")) is not int
                or state.get("version") != cls.VERSION
                or state.get("algorithm") != cls.ALGORITHM
                or type(state.get("state")) is not int
            ):
                raise ValueError("Version ou état RNG non pris en charge")
            return cls(state["state"])
        seed = hashlib.sha256(
            ("jeux-rpg-simulation-v1:" + str(session_id)).encode("utf-8")
        ).digest()
        return cls(int.from_bytes(seed[:8], "big"))

    def __call__(self):
        self.state = (self.state + self.GAMMA) & self.MASK
        value = self.state
        value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & self.MASK
        value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & self.MASK
        value ^= value >> 31
        return (value >> 11) * (1.0 / (1 << 53))

    def export_state(self):
        return {
            "version": self.VERSION,
            "algorithm": self.ALGORITHM,
            "state": self.state,
        }
