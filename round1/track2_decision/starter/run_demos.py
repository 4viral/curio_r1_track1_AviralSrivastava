"""Runs every Track 2 scenario and writes outputs/demo_*.json.

    cd round1/track2_decision && python starter/run_demos.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "common"))
from decision import decide, parse_mission, check_format  # noqa: E402
from demo_output import run_demo  # noqa: E402

DATA = HERE.parent
scenarios = json.loads((DATA / "scenarios.json").read_text())
prior = {e["id"]: e for e in json.loads((DATA / "prior_experiences.json").read_text())}

for sc in scenarios:
    def go(sc=sc):
        mission = parse_mission(sc["instruction"])
        out = decide(sc["instruction"], sc["current_observation"],
                     [prior[i] for i in sc["prior_experience_ids"]], sc["current_run_memory"])
        out["format_problems"] = check_format(out["action"], sc["current_observation"])
        return {"mission": mission, "decision": out}
    run_demo(sc["id"], go, sc)
