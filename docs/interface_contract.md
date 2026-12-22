# Curio interface contract (v1)

Every track builds one component. In Round 2, teams of three (one person per track) plug them
together. This file fixes what each component receives and returns, so the pieces fit.
You may extend these formats (add fields). Do not rename or remove fields without writing it
down in your README under "Interface changes".

## Shared types

### Observation (from the environment)
```json
{
  "step": 3,
  "location_id": "L1",
  "pose": {"x": 0.0, "y": 4.0, "heading": "N"},
  "exits": [{"direction": "E", "doorway": true}, {"direction": "N", "doorway": true}],
  "image": "runs/demo/images/step_003_L1.png",
  "last_action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "N"},
  "last_outcome": {"status": "success"},
  "actions_remaining": 57,
  "done": false
}
```
* `location_id` is a marker on each room's doorway. Same id = same room.
* `pose` is odometry in metres (north = +y). It can be slightly noisy.
* A doorway in `exits` is **not** a promise that it is open. Only moving through it tells you.
* After `EXPLORE`, `last_outcome.glimpses` lists big objects seen through each doorway,
  e.g. `{"W": ["counter", "fridge", "stove"]}`. Signs appear as `"sign:<text>"`.

### Detection (from the vision component, `FakeVision.detect(image)`)
```json
{"det_id": "d0", "label": "cup", "confidence": 0.89, "bbox": [517, 121, 16, 17],
 "bearing_deg": 82.9, "distance_m": 0.81, "partially_visible": false,
 "attributes": {"color": "red"},
 "relations": [{"type": "on", "target": "d4"}, {"type": "next_to", "target": "d2"}]}
```
* `det_id` is only valid for **this** observation. `d0` at step 3 and `d0` at step 9 can be
  different objects. Working out which detections are the same real object is your job.
* `partially_visible: true` means something hides it. Colour and relations are missing until you `INSPECT` it.
* `bearing_deg` is relative to the agent's heading: 0 = ahead, positive = to the left (counter-clockwise).

### Action (to the environment)
| action | arguments | what it does |
|---|---|---|
| `EXPLORE` | none | Look through every doorway. Fills `glimpses`. |
| `MOVE_TO_ADJACENT_LOCATION` | `direction`: N/E/S/W | Walk through a doorway. Can fail: `no_doorway`, `door_locked`. |
| `INSPECT` | `target`: det_id | Get a closer look. Reveals hidden attributes and relations next observation. |
| `TAKE_PICTURE` | `target`: det_id | Saves an evidence image. |
| `RETURN` | none | Walks back to the start using only doorways you already walked through. Each room passed costs one action. |
| `STOP_AND_REPORT` | `report`: `{"found": bool, "summary": str, ...}` | Ends the mission. |

Every action, including failed ones, uses one action from the budget.

### Event (what memory stores)
```json
{"step": 4, "location_id": "L1", "pose": {...}, "observed": [{"label": "plant", "attributes": {}}],
 "action": {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": "N"},
 "outcome": {"status": "failed", "reason": "door_locked"}, "arrived_at": "L1"}
```

### Prior experience
See `round1/track1_memory/prior_experiences.json`. Each one has `situation`, `action`,
`outcome`, `lesson`, `times_observed`, `last_seen`, `tags`, `environment`.

## Component functions

| component | function | input | output |
|---|---|---|---|
| Memory (Track 1) | `add_event(event)` | Event | none |
| | `get_context(current_observation)` | Observation (+ detections) | `{"prior": [...], "current_run": [...], "conflicts": [...], "unknowns": [...]}` |
| | `get_start_information()` | none | `{"start": "L0", "route": [...]}` |
| Decision (Track 2) | `decide(instruction, current_observation, prior_experiences, current_run_memory)` | as named | `{"action": {...}, "reason": str, "confidence": float, "unknowns": [str], "source": "llm"/"rules"/"fallback"}` |
| Spatial (Track 3) | `update_world_model(observation)` | Observation + detections | none |
| | `get_spatial_context(location)` | location id | known neighbours, objects, relations, unknown exits |
| | `get_map()` | none | full current belief (graph or dict) |

## Memory that lasts between runs (Round 2)
Your `Agent` class may define `save(path)` and `load(path)`. `run_agent.py --memory-out` / `--memory-in` call them.

## Layout events
A layout may contain `events` that fire the first time the agent walks out of a room (an object moves, a door locks
or opens). Your agent is never told. It has to notice.

## Uncertainty labels (all tracks)
Use these four words when a fact's status matters: `known`, `unknown`, `inferred`, `contradicted`.
Attach `source` (which step or experience id) and, if you can, `confidence` (0 to 1).
Memory beliefs also carry `observed_at`, `kind` (observed/inferred) and `persistence` (persistent/temporary).
