"""Track 3 starter. Coordinate maths and replay are done. The world model is yours.

Keep update_world_model / get_spatial_context / get_map for Round 2.
Store each object with separate identity, location, state and relations, e.g.
    {"id": "cup_A", "label": "cup", "location": "R4", "xy": [4.1, 8.8],
     "state": {"partially_visible": False, "attributes": {"color": "red"}},
     "relations": [("next_to", "saucer_B")], "last_seen_step": 7,
     "status": "known", "history": [...]}
"""
import math

HEADING_DEG = {"N": 90.0, "E": 0.0, "S": -90.0, "W": 180.0}


def to_world_xy(pose, bearing_deg, distance_m):
    """Detection (relative to the agent) -> world x, y in metres. North = +y, bearing positive = left."""
    a = math.radians(HEADING_DEG[pose["heading"]] + bearing_deg)
    return pose["x"] + distance_m * math.cos(a), pose["y"] + distance_m * math.sin(a)


class WorldModel:
    def __init__(self):
        self.snapshots = {}  # step -> copy of get_map(), handy for before/after demos

    # ---------------------------------------------------------- Round 2 API
    def update_world_model(self, observation):
        raise NotImplementedError("update_world_model")

    def get_spatial_context(self, location):
        """-> neighbours (with status), objects here, relations, unknown exits"""
        raise NotImplementedError

    def get_map(self):
        raise NotImplementedError

    # ---------------------------------------------------------- reasoning queries
    def relation_between(self, obj_a, obj_b):
        raise NotImplementedError

    def connection_between(self, room_a, room_b):
        raise NotImplementedError

    def reachable_rooms(self, start):
        """Rooms reachable using connections known to be open."""
        raise NotImplementedError

    def shortest_known_route(self, room_a, room_b):
        raise NotImplementedError

    def unverified_connections(self):
        """Doorways seen but never walked through."""
        raise NotImplementedError

    def last_seen(self, label, **attributes):
        """-> where an object was last observed, when, and with what confidence"""
        raise NotImplementedError

    def promising_unexplored(self):
        """Unexplored places worth a visit, each with a reason (curiosity hook)."""
        raise NotImplementedError
