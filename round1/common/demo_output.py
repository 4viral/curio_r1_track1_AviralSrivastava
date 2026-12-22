"""Standard demo output format for every track.

Each demo writes outputs/demo_<id>.json:
    {"demo": "<id>", "input": ..., "output": ..., "status": "ok" | "not_implemented" | "error", "note": "..."}
Judges read these files, so keep the format.
"""
import json
import traceback
from pathlib import Path


def run_demo(demo_id, fn, inp, out_dir="outputs", note=""):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    rec = {"demo": demo_id, "input": inp, "output": None, "status": "ok", "note": note}
    try:
        rec["output"] = fn()
    except NotImplementedError as e:
        rec["status"] = "not_implemented"
        rec["note"] = str(e) or note
    except Exception:
        rec["status"] = "error"
        rec["note"] = traceback.format_exc(limit=3)
    Path(out_dir, f"demo_{demo_id}.json").write_text(json.dumps(rec, indent=2, default=str))
    print(f"[{rec['status']:>15}] {demo_id}")
    return rec
