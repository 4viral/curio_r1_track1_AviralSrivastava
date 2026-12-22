"""Replays the observations into your WorldModel and writes outputs/demo_*.json.

    cd round1/track3_spatial && python starter/run_demos.py
"""
import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "common"))
from world_model import WorldModel  # noqa: E402
from demo_output import run_demo  # noqa: E402

obs = [json.loads(l) for l in (HERE.parent / "observations.jsonl").read_text().splitlines()]
wm = WorldModel()


def feed(upto):
    for o in obs[len(wm.snapshots):upto]:
        wm.update_world_model(o)
        wm.snapshots[o["t"]] = copy.deepcopy(wm.get_map())


def step(n):
    def f():
        feed(n)
        return wm.get_map()
    return f


run_demo("1_map_first_10", step(10), "observations 0-9")
run_demo("1b_unverified_after_10", lambda: wm.unverified_connections(), "after observations 0-9")
run_demo("2_relation", lambda: wm.relation_between("cup", "saucer"), "cup vs saucer, after obs 0-9")
run_demo("3_connection", lambda: wm.connection_between("R2", "R4"), "R2 vs R4")
run_demo("4_new_room", lambda: (feed(12), wm.snapshots.get(10), wm.get_map())[1:], "before/after obs 10-11")
run_demo("5_contradiction", lambda: (feed(len(obs)), wm.get_map())[1], "all observations: show old and new beliefs")
run_demo("6_queries", lambda: {
    "reachable_from_R0": wm.reachable_rooms("R0"),
    "route_R0_to_R4": wm.shortest_known_route("R0", "R4"),
    "red_cup_last_seen": wm.last_seen("cup", color="red"),
}, "end of sequence")
run_demo("7_promising_unexplored", wm.promising_unexplored, "end of sequence")
