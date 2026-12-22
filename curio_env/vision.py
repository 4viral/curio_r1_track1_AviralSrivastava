"""Fake vision component.

Stands in for an object detector so nobody needs a GPU or a vision model.
It returns the detections the environment generated for an image.

noise="clean"  : exact detections (default for Round 1 practice)
noise="noisy"  : confidence jitter, occasional label confusion (cup -> mug),
                 and occasional low-confidence false positives. Use this to test robustness.

You can replace this class with a real detector later, as long as detect() returns
the same format (see docs/interface_contract.md).
"""
import copy
import random


class FakeVision:
    def __init__(self, env, noise="clean", seed=0):
        self.env = env
        self.noise = noise
        self.rng = random.Random(seed)

    def detect(self, image_path):
        dets = copy.deepcopy(self.env._image_registry.get(str(image_path), []))
        if self.noise == "noisy":
            for d in dets:
                d["confidence"] = round(min(0.99, max(0.05, d["confidence"] + self.rng.gauss(0, 0.08))), 2)
                if d["label"] == "cup" and self.rng.random() < 0.15:
                    d["label"] = "mug"
            if self.rng.random() < 0.2:
                dets.append({"det_id": f"d{len(dets)}", "label": self.rng.choice(["cup", "bowl", "bottle"]),
                             "confidence": round(self.rng.uniform(0.2, 0.45), 2),
                             "bearing_deg": round(self.rng.uniform(-170, 170), 1),
                             "distance_m": round(self.rng.uniform(0.5, 2.0), 2),
                             "partially_visible": False, "attributes": {}, "relations": [],
                             "false_positive_hint": None})
                dets[-1].pop("false_positive_hint")
        return dets
