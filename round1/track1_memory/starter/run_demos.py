"""Runs every required Track 1 demo and writes outputs/demo_*.json.

    cd round1/track1_memory && python starter/run_demos.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "common"))
from memory import Memory, load_events  # noqa: E402
from demo_output import run_demo  # noqa: E402

DATA = HERE.parent
situations = {q["id"]: q for q in json.loads((DATA / "test_situations.json").read_text())}

mem = Memory(DATA / "prior_experiences.json")
for ev in load_events(DATA / "current_run_example.jsonl"):
    mem.add_event(ev)

run_demo("1_retrieve", lambda: mem.retrieve(situations["q1_retrieve"]["situation"]), situations["q1_retrieve"])
new_event = {"step": 12, "location_id": "L1", "observed": [{"label": "plant", "attributes": {}}],
             "action": {"action": "EXPLORE"}, "outcome": {"status": "success"}, "arrived_at": "L1"}
run_demo("2_add_observation", lambda: (mem.add_event(new_event), mem.last_seen_at("L1"))[1], new_event)
run_demo("3_failed_actions", mem.failed_actions, "current_run_example.jsonl")
run_demo("4_conflict", lambda: mem.get_context({"location_id": "L1", **situations["q3_conflict"]["situation"]}),
         situations["q3_conflict"])
run_demo("5_start_and_route", mem.get_start_information, None)
run_demo("6_nothing_relevant", lambda: mem.retrieve(situations["q5_unknown"]["situation"]), situations["q5_unknown"])

mem2 = Memory(DATA / "prior_experiences.json")
for ev in load_events(DATA / "current_run_door_changes.jsonl"):
    mem2.add_event(ev)
run_demo("7_door_now", lambda: mem2.get_context({"location_id": "L1"}), situations["q6_door_now"])
run_demo("8_consolidation", lambda: [vars(b) for b in (mem.consolidate() or mem.beliefs) if b.persistence == "persistent"],
         "all prior experiences + current run")
