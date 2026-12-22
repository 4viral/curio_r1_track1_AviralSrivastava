"""Play the environment yourself. Best way to understand what an agent can see."""
import json


class Agent:
    def reset(self, mission):
        print("MISSION:", mission)

    def act(self, obs, detections):
        print("\n--- step", obs["step"], "| at", obs["location_id"], "| facing", obs["pose"]["heading"],
              "| actions left", obs["actions_remaining"])
        print("last outcome:", json.dumps(obs["last_outcome"]))
        print("exits:", [e["direction"] for e in obs["exits"]])
        for d in detections:
            print(f"  {d['det_id']}: {d['label']} conf={d['confidence']} attrs={d['attributes']} "
                  f"rel={d['relations']} partial={d['partially_visible']}")
        print("image:", obs["image"])
        print("Commands: e | m N/E/S/W | i d3 | p d3 | r | s")
        while True:
            cmd = input("> ").split()
            if not cmd:
                continue
            c = cmd[0]
            if c == "e":
                return {"action": "EXPLORE"}
            if c == "m" and len(cmd) == 2:
                return {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": cmd[1].upper()}
            if c == "i" and len(cmd) == 2:
                return {"action": "INSPECT", "target": cmd[1]}
            if c == "p" and len(cmd) == 2:
                return {"action": "TAKE_PICTURE", "target": cmd[1]}
            if c == "r":
                return {"action": "RETURN"}
            if c == "s":
                found = input("found target? y/n > ").strip() == "y"
                return {"action": "STOP_AND_REPORT", "report": {"found": found, "summary": input("summary > ")}}
