"""Moves randomly. A floor to beat, not a solution."""
import random


class Agent:
    def reset(self, mission):
        self.rng = random.Random(0)

    def act(self, obs, detections):
        if obs["actions_remaining"] <= 1:
            return {"action": "STOP_AND_REPORT", "report": {"found": False, "summary": "ran out of actions"}}
        d = self.rng.choice([e["direction"] for e in obs["exits"]])
        return {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": d}
