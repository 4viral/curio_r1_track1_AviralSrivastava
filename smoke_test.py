"""Check that the kit runs on this machine. Run from the kit folder:

    python smoke_test.py
"""
import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ok = True


def check(name, fn):
    global ok
    try:
        fn()
        print(f"ok    {name}")
    except Exception as e:  # report every problem, not just the first
        ok = False
        print(f"FAIL  {name}: {e}")


def python_version():
    if sys.version_info < (3, 10):
        raise RuntimeError(f"Python 3.10+ needed, found {sys.version.split()[0]}")


def pillow():
    import PIL  # noqa: F401


def simulator():
    sys.path.insert(0, str(ROOT))
    from curio_env import CurioEnv, FakeVision
    with tempfile.TemporaryDirectory() as tmp:
        env = CurioEnv(ROOT / "layouts" / "practice.json", run_dir=tmp)
        obs = env.reset()
        FakeVision(env).detect(obs["image"])
        env.step({"action": "EXPLORE"})
        env.close()


def starter(track, module):
    def run():
        folder = ROOT / "round1" / track / "starter"
        sys.path[:0] = [str(folder), str(ROOT / "round1" / "common")]
        spec = importlib.util.spec_from_file_location(f"{track}_{module}", folder / f"{module}.py")
        spec.loader.exec_module(importlib.util.module_from_spec(spec))
    return run


check("python version", python_version)
check("pillow installed", pillow)
check("simulator reset and one step", simulator)
check("track 1 starter imports", starter("track1_memory", "memory"))
check("track 2 starter imports", starter("track2_decision", "decision"))
check("track 3 starter imports", starter("track3_spatial", "world_model"))

print("\nall good, pick a track" if ok else "\nfix the FAIL lines above, then run this again")
sys.exit(0 if ok else 1)
