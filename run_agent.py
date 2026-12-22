"""Run an agent in a layout and write a log.

    python run_agent.py --layout layouts/practice.json --agent example_agents/random_agent.py
    python run_agent.py --layout layouts/practice.json --agent example_agents/keyboard_agent.py

An agent file must define a class `Agent` with:
    reset(mission: str) -> None
    act(observation: dict, detections: list) -> dict   # one action, see README
Optional, for memory that lasts between runs:
    load(path) -> None    called before reset() when --memory-in is given
    save(path) -> None    called after the run when --memory-out is given
"""
import argparse
import importlib.util
import json
from pathlib import Path

from curio_env import CurioEnv, FakeVision

MISSION = ("Find the cup next to the saucer, take a picture, and return to the starting point. "
           "Do not enter the kitchen.")


def load_agent(path):
    spec = importlib.util.spec_from_file_location("agent_module", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.Agent()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--layout", default="layouts/practice.json")
    ap.add_argument("--agent", required=True)
    ap.add_argument("--run-dir", default=None)
    ap.add_argument("--noise", default="clean", choices=["clean", "noisy"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--memory-in", default=None)
    ap.add_argument("--memory-out", default=None)
    args = ap.parse_args()

    run_dir = args.run_dir or f"runs/{Path(args.layout).stem}_{Path(args.agent).stem}"
    env = CurioEnv(args.layout, run_dir=run_dir, seed=args.seed)
    vision = FakeVision(env, noise=args.noise, seed=args.seed)
    agent = load_agent(args.agent)

    if args.memory_in and hasattr(agent, "load"):
        agent.load(args.memory_in)
    obs = env.reset()
    agent.reset(MISSION)
    while not obs["done"]:
        dets = vision.detect(obs["image"])
        action = agent.act(obs, dets)
        obs = env.step(action)
    env.close()
    if args.memory_out and hasattr(agent, "save"):
        Path(args.memory_out).parent.mkdir(parents=True, exist_ok=True)
        agent.save(args.memory_out)
    print(json.dumps(env.summary(), indent=2))
    print(f"Log: {run_dir}/log.jsonl")


if __name__ == "__main__":
    main()
