"""Track 1 implementation: Agent Memory with provenance, conflict tracking, and consolidation."""
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class Belief:
    """One remembered fact, with where it came from (provenance)."""
    fact: str                      # e.g. "door N of L1 is locked"
    location: str | None           # e.g. "L1"
    source: str                    # step number ("step:9") or experience id ("exp_001")
    observed_at: int | str         # step number, or a date for prior experiences
    confidence: float              # 0 to 1
    status: str = "known"          # known | unknown | inferred | contradicted
    kind: str = "observed"         # observed | inferred
    persistence: str = "temporary" # persistent (e.g. "kitchens have fridges") | temporary (e.g. "door locked now")
    supporting: list = field(default_factory=list)   # sources that agree
    counterexamples: list = field(default_factory=list)


class Memory:
    def __init__(self, prior_path):
        self.prior = json.loads(Path(prior_path).read_text())
        self.events = []      # current-run events, in order
        self.beliefs = []     # Belief objects, built from events and consolidation

    # ------------------------------------------------------------ prior layer
    def retrieve(self, situation, k=3):
        """Return up to k relevant prior experiences as [(experience, score), ...].
        Return [] when nothing is relevant (test q5_unknown)."""
        loc_type = (situation.get("location_type") or "").lower()
        visible = {v.lower() for v in situation.get("visible", [])}
        # Also include objects glimpsed through doorways (e.g. q2_kitchen_glimpse)
        for items in situation.get("glimpses", {}).values():
            visible.update(item.lower() for item in items)
        mission = (situation.get("mission") or "").lower()
        mission_words = {w for w in mission.split() if len(w) > 2}

        scored = []
        for exp in self.prior:
            exp_sit = exp.get("situation", {})
            exp_loc = (exp_sit.get("location_type") or "").lower()
            exp_vis = {v.lower() for v in exp_sit.get("visible", [])}
            exp_mission = (exp_sit.get("mission") or "").lower()
            exp_mission_words = {w for w in exp_mission.split() if len(w) > 2}
            exp_tags = {t.lower() for t in exp.get("tags", [])}

            score = 0.0

            # Strong match on location type
            if loc_type and loc_type == exp_loc:
                score += 3.0
            elif loc_type and loc_type in exp_tags:
                score += 1.5

            # Overlap on visible objects
            vis_overlap = visible & exp_vis
            if vis_overlap:
                score += 2.0 * len(vis_overlap)

            # Overlap on mission keywords (only count meaningfully when location or objects also align)
            if mission and exp_mission and (mission == exp_mission or mission in exp_mission or exp_mission in mission):
                score += 1.0
            elif mission_words & exp_mission_words:
                score += 0.25 * len(mission_words & exp_mission_words)

            # Threshold so unrelated queries (like q5_unknown: garage/car) return []
            if score >= 2.0:
                # Tiny tie-breaker for frequently observed experiences
                score += min(exp.get("times_observed", 1) * 0.05, 0.3)
                scored.append((exp, round(score, 3)))

        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]

    # ------------------------------------------------------- current-run layer
    def add_event(self, event):
        self.events.append(event)
        self._update_beliefs(event)

    def _mark_door_contradictions(self, location_id, direction, new_state, source):
        """Mark older beliefs about the same door with a different state as contradicted."""
        prefix = f"door {direction} of {location_id} is "
        for b in self.beliefs:
            if b.persistence == "temporary" and b.fact.startswith(prefix) and not b.fact.endswith(new_state):
                b.status = "contradicted"
                if source not in b.counterexamples:
                    b.counterexamples.append(source)

    def _update_beliefs(self, event):
        """Turn an event into Beliefs with provenance. Mark older beliefs it contradicts."""
        step = event.get("step")
        loc = event.get("location_id")
        source = f"step:{step}"
        action = event.get("action", {})
        outcome = event.get("outcome", {})

        # 1. Observed objects at this location
        for obj in event.get("observed", []):
            label = obj.get("label")
            if label:
                self.beliefs.append(Belief(
                    fact=f"saw {label} at {loc}",
                    location=loc,
                    source=source,
                    observed_at=step,
                    confidence=0.95 if not obj.get("partially_visible") else 0.6,
                    status="known",
                    kind="observed",
                    persistence="temporary",
                    supporting=[source],
                ))

        # 2. Door state changes from MOVE_TO_ADJACENT_LOCATION
        if action.get("action") == "MOVE_TO_ADJACENT_LOCATION":
            direction = action.get("direction")
            status = outcome.get("status")
            reason = outcome.get("reason")
            arrived = event.get("arrived_at")

            if status == "failed" and reason == "door_locked":
                self._mark_door_contradictions(loc, direction, "locked", source)
                self.beliefs.append(Belief(
                    fact=f"door {direction} of {loc} is locked",
                    location=loc,
                    source=source,
                    observed_at=step,
                    confidence=0.95,
                    status="known",
                    kind="observed",
                    persistence="temporary",
                    supporting=[source],
                ))
            elif status == "success" and arrived and arrived != loc:
                self._mark_door_contradictions(loc, direction, "open", source)
                self.beliefs.append(Belief(
                    fact=f"door {direction} of {loc} is open (leads to {arrived})",
                    location=loc,
                    source=source,
                    observed_at=step,
                    confidence=0.95,
                    status="known",
                    kind="observed",
                    persistence="temporary",
                    supporting=[source],
                ))

        # 3. Glimpses from EXPLORE
        for direction, seen_items in outcome.get("glimpses", {}).items():
            if seen_items:
                items_str = ", ".join(seen_items)
                self.beliefs.append(Belief(
                    fact=f"glimpsed {items_str} {direction} of {loc}",
                    location=loc,
                    source=source,
                    observed_at=step,
                    confidence=0.8,
                    status="known",
                    kind="observed",
                    persistence="temporary",
                    supporting=[source],
                ))

    def visited(self):
        """Return unique visited location IDs in order of first visit."""
        seen = []
        for ev in self.events:
            for loc in (ev.get("location_id"), ev.get("arrived_at")):
                if loc and loc not in seen:
                    seen.append(loc)
        return seen

    def last_seen_at(self, location_id):
        """Return the most recent event recorded at location_id."""
        for ev in reversed(self.events):
            if ev.get("location_id") == location_id:
                return ev
        return None

    def failed_actions(self):
        """Return all events where outcome status != 'success'."""
        return [ev for ev in self.events if ev.get("outcome", {}).get("status") != "success"]

    def get_start_information(self):
        """-> {"start": "L0", "route": ["L0", "L1", ...]}"""
        if not self.events:
            return {"start": None, "route": []}
        start = self.events[0].get("location_id")
        route = [start]
        for ev in self.events:
            arrived = ev.get("arrived_at")
            if arrived and arrived != route[-1]:
                route.append(arrived)
        return {"start": start, "route": route}

    # ------------------------------------------------------------- both layers
    def get_context(self, current_observation):
        """-> {"prior": [...], "current_run": [...], "conflicts": [...], "unknowns": [...]}
        unknowns: what memory has no evidence about (a curiosity signal)."""
        loc = current_observation.get("location_id")

        # 1. Prior matches
        prior_matches = self.retrieve(current_observation)
        prior_out = [{"experience": exp, "score": score} for exp, score in prior_matches]

        # 2. Current-run beliefs for this location
        current_beliefs = [asdict(b) for b in self.beliefs if (loc is None or b.location == loc)]

        # 3. Conflicts:
        #    (a) prior recommends a direction that is currently known to be locked here
        #    (b) current-run beliefs that were contradicted by newer events
        conflicts = []
        locked_dirs = {}
        for b in self.beliefs:
            if (loc is None or b.location == loc) and b.status == "known" and " is locked" in b.fact:
                parts = b.fact.split()
                if len(parts) >= 2:
                    locked_dirs[parts[1]] = b

        for exp, score in prior_matches:
            act = exp.get("action", {})
            if act.get("action") == "MOVE_TO_ADJACENT_LOCATION" and exp.get("outcome")=="success":
                direction = act.get("direction")
                if direction in locked_dirs:
                    conflicts.append({
                        "type": "prior_vs_current",
                        "prior_id": exp.get("id"),
                        "prior_suggestion": f"MOVE {direction}",
                        "current_fact": locked_dirs[direction].fact,
                        "current_source": locked_dirs[direction].source,
                    })

        for b in self.beliefs:
            if (loc is None or b.location == loc) and b.status == "contradicted":
                conflicts.append({
                    "type": "state_change",
                    "belief": b.fact,
                    "source": b.source,
                    "counterexamples": b.counterexamples,
                })

        # 4. Unknowns: directions at this location with no movement/door belief yet
        unknowns = []
        if loc:
            known_dirs = set()
            for b in self.beliefs:
                if b.location == loc and b.fact.startswith("door "):
                    known_dirs.add(b.fact.split()[1])
            for d in ("N", "S", "E", "W"):
                if d not in known_dirs:
                    unknowns.append(f"state of door {d} at {loc}")
        if not prior_matches:
            unknowns.append("no relevant prior experience for this situation")

        return {
            "prior": prior_out,
            "current_run": current_beliefs,
            "conflicts": conflicts,
            "unknowns": unknowns,
        }

    def consolidate(self, min_support=3):
        """Turn repeated observations into a cautious lesson (a persistent Belief).
        Keep the supporting sources. A counterexample lowers confidence, it doesn't delete."""
        # Group prior experiences by (location_type, action_name, direction)
        groups = {}
        for exp in self.prior:
            loc_type = exp.get("situation", {}).get("location_type", "any")
            act = exp.get("action", {})
            key = (loc_type, act.get("action"), act.get("direction"))
            groups.setdefault(key, []).append(exp)

        new_persistent = []
        for (loc_type, action_name, direction), exps in groups.items():
            supporting = [e["id"] for e in exps if e.get("outcome") == "success"]
            counterexamples = [e["id"] for e in exps if e.get("outcome") != "success"]
            total_obs = sum(e.get("times_observed", 1) for e in exps if e.get("outcome") == "success")

            if total_obs >= min_support:
                total = total_obs + len(counterexamples)
                confidence = round(total_obs / total, 2) if total else 0.5
                dir_part = f" {direction}" if direction else ""
                fact = f"In {loc_type}, {action_name}{dir_part} usually succeeds"
                if counterexamples:
                    fact += " (with exceptions)"

                belief = Belief(
                    fact=fact,
                    location=loc_type,
                    source="consolidation",
                    observed_at="prior_experiences",
                    confidence=confidence,
                    status="inferred",
                    kind="inferred",
                    persistence="persistent",
                    supporting=supporting,
                    counterexamples=counterexamples,
                )
                self.beliefs.append(belief)
                new_persistent.append(belief)

        return new_persistent

    def save(self, path):
        Path(path).write_text(json.dumps({"events": self.events,
                                          "beliefs": [asdict(b) for b in self.beliefs]}, indent=2))


def load_events(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]