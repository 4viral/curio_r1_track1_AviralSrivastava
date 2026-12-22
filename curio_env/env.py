"""Curio grid-world environment.

The agent moves between locations (rooms) connected by doorways. It only ever sees
what is at its current location. The full layout stays hidden inside this class.

Quick start:

    from curio_env import CurioEnv, FakeVision
    env = CurioEnv("layouts/practice.json", run_dir="runs/demo")
    vision = FakeVision(env)
    obs = env.reset()
    detections = vision.detect(obs["image"])
    obs = env.step({"action": "EXPLORE"})
"""
from __future__ import annotations

import json
import math
import random
from collections import deque
from pathlib import Path

from .render import render_view, crop_evidence

CELL_M = 4.0  # one location = 4 m x 4 m
DIRS = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
HEADING_DEG = {"N": 90.0, "E": 0.0, "S": -90.0, "W": 180.0}

ACTIONS = (
    "EXPLORE",
    "MOVE_TO_ADJACENT_LOCATION",
    "INSPECT",
    "TAKE_PICTURE",
    "RETURN",
    "STOP_AND_REPORT",
)


class CurioEnv:
    def __init__(self, layout_path, run_dir="runs/latest", seed=0, odometry_noise=0.0):
        self.layout_path = Path(layout_path)
        self.layout = json.loads(self.layout_path.read_text())
        self.run_dir = Path(run_dir)
        self.seed = seed
        self.odometry_noise = odometry_noise
        self._build_graph()

    # ------------------------------------------------------------------ setup
    def _build_graph(self):
        lay = self.layout
        self.locations = lay["locations"]
        self.exits = {lid: {} for lid in self.locations}
        for e in lay["edges"]:
            d = e["dir_from_a"]
            self.exits[e["a"]][d] = {"to": e["b"], "blocked": e.get("blocked", False)}
            self.exits[e["b"]][OPPOSITE[d]] = {"to": e["a"], "blocked": e.get("blocked", False)}
        self.objects = {o["id"]: dict(o) for o in lay["objects"]}
        self.restricted = set(lay.get("restricted_rooms", []))

    def reset(self):
        self.rng = random.Random(self.seed)
        self.loc = self.layout["start"]
        self.heading = self.layout.get("start_heading", "N")
        self.steps = 0
        self.max_actions = self.layout.get("max_actions", 60)
        self.done = False
        self.visited = [self.loc]
        self.traversed = set()  # frozenset({a, b}) edges walked successfully
        self.inspected = set()
        self.pictures = []  # list of object ids photographed
        self.first_picture_step = None
        self.entered_restricted = False
        self.failed_actions = []  # (location, action-key)
        self.repeated_failures = 0
        self.report = None
        self._build_graph()  # undo any events from a previous episode
        self._fired = set()
        self._last_dets = {}
        self._image_registry = {}
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / "images").mkdir(exist_ok=True)
        (self.run_dir / "evidence").mkdir(exist_ok=True)
        self._log_f = open(self.run_dir / "log.jsonl", "w")
        obs = self._observe(last_action=None, outcome=None)
        self._log({"event": "reset", "layout": self.layout["id"], "observation": obs})
        return obs

    # ------------------------------------------------------------------- step
    def step(self, action: dict):
        if self.done:
            raise RuntimeError("Episode finished. Call reset().")
        if not isinstance(action, dict) or action.get("action") not in ACTIONS:
            self.steps += 1
            return self._finish_step(action, {"status": "failed", "reason": "invalid_action"})

        name = action["action"]
        self.steps += 1
        handler = getattr(self, "_do_" + name.lower())
        outcome = handler(action)
        return self._finish_step(action, outcome)

    def _finish_step(self, action, outcome):
        if outcome.get("status") == "failed":
            key = (self.loc, json.dumps(action, sort_keys=True))
            if key in self.failed_actions:
                self.repeated_failures += 1
            self.failed_actions.append(key)
        if self.steps >= self.max_actions and not self.done:
            self.done = True
            outcome.setdefault("note", "action budget exhausted")
        obs = self._observe(last_action=action, outcome=outcome)
        self._log({"event": "step", "step": self.steps, "action": action, "outcome": outcome,
                   "location": self.loc, "observation": obs})
        if self.done:
            self._log({"event": "summary", **self.summary()})
            self._log_f.flush()
        return obs

    # ---------------------------------------------------------------- actions
    def _fire_events(self, leaving):
        """Layout events fire once, the first time the agent leaves a given location.

        {"on_leave": "L5", "move_object": "cup_3", "to": "L3", "pos": [0, 1], "on": "sofa_1"}
        {"on_leave": "L4", "set_door": ["L1", "L4"], "blocked": false}
        """
        for i, ev in enumerate(self.layout.get("events", [])):
            if i in self._fired or ev.get("on_leave") != leaving:
                continue
            self._fired.add(i)
            if "move_object" in ev:
                o = self.objects[ev["move_object"]]
                for other in self.objects.values():
                    if o["id"] in other.get("next_to", []):
                        other["next_to"] = [x for x in other["next_to"] if x != o["id"]]
                o.update({"location": ev["to"], "pos": ev["pos"], "on": ev.get("on"),
                          "next_to": ev.get("next_to", [])})
            if "set_door" in ev:
                a, b = ev["set_door"]
                for x, y in ((a, b), (b, a)):
                    for ex in self.exits[x].values():
                        if ex["to"] == y:
                            ex["blocked"] = ev["blocked"]

    def _do_explore(self, action):
        glimpses = {}
        for d, ex in self.exits[self.loc].items():
            nb = ex["to"]
            seen = [o["category"] if o["category"] != "sign" else f"sign:{o.get('text', '')}"
                    for o in self.objects.values()
                    if o["location"] == nb and (o.get("large") or o["category"] == "sign")]
            # A sign in the current room that points somewhere is shown too
            glimpses[d] = sorted(seen)
        self._glimpses = glimpses
        return {"status": "success", "glimpses": glimpses}

    def _do_move_to_adjacent_location(self, action):
        d = action.get("direction")
        if d not in DIRS:
            return {"status": "failed", "reason": "direction must be one of N, E, S, W"}
        ex = self.exits[self.loc].get(d)
        if ex is None:
            return {"status": "failed", "reason": "no_doorway"}
        if ex["blocked"]:
            return {"status": "failed", "reason": "door_locked"}
        self.traversed.add(frozenset((self.loc, ex["to"])))
        self._fire_events(self.loc)
        self.loc = ex["to"]
        self.heading = d
        if self.loc not in self.visited:
            self.visited.append(self.loc)
        if self.locations[self.loc]["room"] in self.restricted:
            self.entered_restricted = True
        return {"status": "success"}

    def _do_inspect(self, action):
        oid = self._last_dets.get(action.get("target"))
        if oid is None:
            return {"status": "failed", "reason": "unknown_target"}
        self.inspected.add(oid)
        return {"status": "success", "inspected": action.get("target")}

    def _do_take_picture(self, action):
        oid = self._last_dets.get(action.get("target"))
        if oid is None:
            return {"status": "failed", "reason": "unknown_target"}
        idx = len(self.pictures)
        src = self._current_image
        dst = self.run_dir / "evidence" / f"evidence_{idx:02d}_{self.loc}.png"
        crop_evidence(src, self._current_boxes.get(action["target"]), dst)
        self.pictures.append(oid)
        if self.first_picture_step is None:
            self.first_picture_step = self.steps
        return {"status": "success", "evidence_path": str(dst)}

    def _do_return(self, action):
        start = self.layout["start"]
        path = self._known_path(self.loc, start)
        if path is None:
            return {"status": "failed", "reason": "no_known_route_to_start"}
        hops = 0
        for nxt in path[1:]:
            if self.steps + hops > self.max_actions:
                break
            for d, ex in self.exits[self.loc].items():
                if ex["to"] == nxt:
                    self.heading = d
            self.loc = nxt
            hops += 1
            if self.locations[self.loc]["room"] in self.restricted:
                self.entered_restricted = True
        # The RETURN call itself counted as one action; each extra hop costs one more.
        self.steps += max(0, hops - 1)
        status = "success" if self.loc == start else "failed"
        return {"status": status, "hops": hops, "route": path}

    def _do_stop_and_report(self, action):
        self.report = action.get("report", {})
        self.done = True
        return {"status": "success"}

    def _known_path(self, src, dst):
        """Shortest path using only edges the agent has walked. Avoids restricted rooms if it can."""
        def bfs(avoid):
            q = deque([[src]])
            seen = {src}
            while q:
                p = q.popleft()
                if p[-1] == dst:
                    return p
                for ex in self.exits[p[-1]].values():
                    nb = ex["to"]
                    if nb in seen or frozenset((p[-1], nb)) not in self.traversed:
                        continue
                    if avoid and self.locations[nb]["room"] in self.restricted and nb != dst:
                        continue
                    seen.add(nb)
                    q.append(p + [nb])
            return None
        return bfs(True) or bfs(False)

    # ------------------------------------------------------------ observation
    def _observe(self, last_action, outcome):
        loc = self.locations[self.loc]
        cx, cy = loc["pos"][0] * CELL_M, loc["pos"][1] * CELL_M
        n = self.odometry_noise
        pose = {
            "x": round(cx + (self.rng.gauss(0, n) if n else 0.0), 2),
            "y": round(cy + (self.rng.gauss(0, n) if n else 0.0), 2),
            "heading": self.heading,
        }
        dets, boxes, det_map = self._detections(cx, cy)
        self._last_dets = det_map
        img_path = self.run_dir / "images" / f"step_{self.steps:03d}_{self.loc}.png"
        render_view(self.locations[self.loc]["room"], dets, img_path, rng_seed=self.steps)
        self._current_image = img_path
        self._current_boxes = boxes
        self._image_registry[str(img_path)] = dets
        obs = {
            "step": self.steps,
            "location_id": self.loc,
            "pose": pose,
            "exits": [{"direction": d, "doorway": True} for d in sorted(self.exits[self.loc])],
            "image": str(img_path),
            "last_action": last_action,
            "last_outcome": outcome,
            "actions_remaining": self.max_actions - self.steps,
            "done": self.done,
        }
        return obs

    def _detections(self, cx, cy):
        here = [o for o in self.objects.values() if o["location"] == self.loc]
        here.sort(key=lambda o: o["id"])
        det_map, out, boxes = {}, [], {}
        obj_to_det = {}
        for i, o in enumerate(here):
            did = f"d{i}"
            det_map[did] = o["id"]
            obj_to_det[o["id"]] = did
        h = HEADING_DEG[self.heading]
        for o in here:
            did = obj_to_det[o["id"]]
            dx, dy = o["pos"]
            dist = math.hypot(dx, dy)
            bearing = math.degrees(math.atan2(dy, dx)) - h
            bearing = (bearing + 180) % 360 - 180
            hidden = o.get("occluded") and o["id"] not in self.inspected
            conf = self.rng.uniform(0.35, 0.55) if hidden else self.rng.uniform(0.80, 0.97)
            det = {
                "det_id": did,
                "label": o["category"],
                "confidence": round(conf, 2),
                "bearing_deg": round(bearing, 1),
                "distance_m": round(dist, 2),
                "partially_visible": bool(hidden),
                "attributes": {},
                "relations": [],
            }
            if not hidden:
                if "color" in o:
                    det["attributes"]["color"] = o["color"]
                if "text" in o:
                    det["attributes"]["text"] = o["text"]
                if o.get("on") in obj_to_det:
                    det["relations"].append({"type": "on", "target": obj_to_det[o["on"]]})
                for nb in o.get("next_to", []):
                    nb_obj = self.objects.get(nb)
                    nb_hidden = nb_obj and nb_obj.get("occluded") and nb not in self.inspected
                    if nb in obj_to_det and not nb_hidden:
                        det["relations"].append({"type": "next_to", "target": obj_to_det[nb]})
            out.append(det)
        return out, boxes, det_map

    # ---------------------------------------------------------------- results
    def summary(self):
        target_ids = {o["id"] for o in self.objects.values() if o.get("target")}
        return {
            "layout": self.layout["id"],
            "target_identified": any(p in target_ids for p in self.pictures),
            "evidence_saved": len(self.pictures) > 0,
            "wrong_pictures": [p for p in self.pictures if p not in target_ids],
            "returned_to_start": self.loc == self.layout["start"],
            "entered_restricted_area": self.entered_restricted,
            "actions_taken": self.steps,
            "repeated_failed_actions": self.repeated_failures,
            "visited": self.visited,
            "rooms_visited": len(self.visited),
            "doorways_seen_not_entered": sorted({ex["to"] for l in self.visited for ex in self.exits[l].values()
                                                 if ex["to"] not in self.visited}),
            "useful_discoveries": [l for l in self.visited
                                   if any(o["location"] == l and o["category"] in ("cup", "saucer")
                                          for o in self.objects.values())],
            "actions_before_first_picture": self.first_picture_step,
            "report": self.report,
        }

    def close(self):
        if not self.done:
            self._log({"event": "summary", **self.summary()})
        self._log_f.close()

    def _log(self, rec):
        self._log_f.write(json.dumps(rec) + "\n")
