"""Draws a simple panoramic 'camera' image for a location.

The picture is for evidence and debugging. Use FakeVision for detections.
Horizontal position = bearing (-180 left edge, +180 right edge, 0 = straight ahead).
"""
from pathlib import Path

from PIL import Image, ImageDraw

W, H = 720, 360
HORIZON = 200

ROOM_COLOURS = {
    "entrance": (222, 214, 196), "hallway": (214, 208, 200), "living_room": (205, 220, 210),
    "kitchen": (232, 228, 206), "dining_room": (226, 210, 200), "study": (204, 210, 226),
    "storage": (190, 190, 190), "bedroom": (220, 206, 226), "corridor": (210, 210, 210),
    "closet": (186, 180, 172), "conservatory": (210, 232, 206),
}
OBJ_STYLE = {  # (width_m, height_m, colour, shape)
    "cup": (0.12, 0.12, None, "cup"), "saucer": (0.18, 0.03, None, "ellipse"),
    "dining_table": (1.6, 0.75, (140, 100, 70), "table"), "desk": (1.2, 0.75, (120, 90, 60), "table"),
    "counter": (1.8, 0.9, (170, 170, 175), "box"), "coffee_table": (0.9, 0.45, (130, 95, 65), "table"),
    "bench": (1.4, 0.45, (150, 120, 80), "table"), "shelf": (0.8, 1.2, (150, 120, 90), "box"),
    "bookshelf": (1.0, 1.9, (110, 80, 55), "box"), "fridge": (0.8, 1.8, (235, 235, 240), "box"),
    "stove": (0.7, 0.9, (60, 60, 60), "box"), "sink": (0.8, 0.9, (190, 200, 205), "box"),
    "sofa": (2.0, 0.8, None, "box"), "tv": (1.1, 0.65, (30, 30, 30), "box"),
    "bed": (2.0, 0.6, (240, 240, 250), "box"), "lamp": (0.3, 1.5, (240, 220, 120), "lamp"),
    "plant": (0.5, 1.0, None, "plant"), "box": (0.5, 0.4, (180, 140, 90), "box"),
    "sign": (0.6, 0.3, (250, 250, 250), "sign"),
}
COLOURS = {"red": (200, 40, 40), "blue": (40, 80, 200), "green": (50, 150, 60), "white": (245, 245, 245),
           "yellow": (230, 200, 40), "grey": (140, 140, 140)}


def _x(bearing):
    return int((bearing + 180.0) / 360.0 * W)


def render_view(room, detections, out_path, rng_seed=0):
    img = Image.new("RGB", (W, H), ROOM_COLOURS.get(room, (210, 210, 210)))
    d = ImageDraw.Draw(img)
    d.rectangle([0, HORIZON, W, H], fill=(165, 150, 130))  # floor
    # Draw far objects first so near ones overlap them.
    layer = {"saucer": 1, "cup": 2, "sign": 3}
    for det in sorted(detections, key=lambda x: (layer.get(x["label"], 0), -x["distance_m"])):
        style = OBJ_STYLE.get(det["label"], (0.5, 0.5, (160, 160, 160), "box"))
        wm, hm, col, shape = style
        col = COLOURS.get(det["attributes"].get("color"), col) or (160, 160, 160)
        scale = 120.0 / max(det["distance_m"], 0.6)  # pixels per metre
        w, h = max(6, int(wm * scale)), max(4, int(hm * scale))
        cx = _x(det["bearing_deg"])
        base = HORIZON + int(40 / max(det["distance_m"], 0.6))
        if det["label"] in ("cup", "saucer"):
            base -= int(0.75 * scale)  # sits on furniture
            if det["label"] == "cup":
                base -= max(2, h // 6)
        box = [cx - w // 2, base - h, cx + w // 2, base]
        if shape == "ellipse":
            d.ellipse(box, fill=col, outline=(90, 90, 90))
        elif shape == "cup":
            d.polygon([(box[0], box[1]), (box[2], box[1]), (box[2] - w // 5, box[3]), (box[0] + w // 5, box[3])],
                      fill=col, outline=(60, 60, 60))
        elif shape == "plant":
            d.rectangle([cx - w // 6, base - h // 3, cx + w // 6, base], fill=(150, 90, 50))
            d.ellipse([box[0], box[1], box[2], base - h // 4], fill=col)
        elif shape == "lamp":
            d.line([cx, base, cx, box[1] + h // 4], fill=(80, 80, 80), width=3)
            d.polygon([(box[0], box[1] + h // 4), (box[2], box[1] + h // 4), (cx, box[1])], fill=col)
        elif shape == "table":
            d.rectangle([box[0], box[1], box[2], box[1] + max(3, h // 8)], fill=col)
            d.rectangle([box[0] + 2, box[1], box[0] + 6, box[3]], fill=col)
            d.rectangle([box[2] - 6, box[1], box[2] - 2, box[3]], fill=col)
        elif shape == "sign":
            d.rectangle(box, fill=col, outline=(0, 0, 0))
            d.text((box[0] + 3, box[1] + 2), det["attributes"].get("text", ""), fill=(0, 0, 0))
        else:
            d.rectangle(box, fill=col, outline=(70, 70, 70))
        if det.get("partially_visible"):
            # Something in front hides part of it.
            d.rectangle([box[0] - 4, (box[1] + box[3]) // 2 - 6, box[2] + 4, box[3] + 4], fill=(120, 110, 100))
        det["bbox"] = [box[0], box[1], box[2] - box[0], box[3] - box[1]]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    return out_path


def crop_evidence(src, bbox, dst):
    img = Image.open(src)
    img.save(dst)
    return dst
