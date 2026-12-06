"""Deterministic plain-English description of a map (north is always at the top of the canvas).

The grader cannot see the drawing, so everything it needs is derived from the stored geometry:
where each feature is (compass terms, relative to the canvas and to its nearest neighbour) and,
for a two-map item, what was added, removed, renamed, moved, resized or re-routed between them.
"""

import math

from agent.writing.diagram_validation import LINE_TYPES, geometry_extent

COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
NEAR_FRACTION = 0.06  # bbox gap (as a fraction of the shorter canvas side) that still counts as "next to"
MOVE_FRACTION = 0.08  # centre shift (same unit) that counts as "moved"
RESIZE_RATIO = 1.3


def _name(feature):
    return f"the {feature['label']}" if not feature["label"].lower().startswith("the ") else feature["label"]


def _kind(feature):
    return feature["type"].replace("_", " ")


def _centre(feature):
    x0, y0, x1, y1 = geometry_extent(feature["geometry"])
    return (x0 + x1) / 2, (y0 + y1) / 2


def _direction(dx, dy):
    """Compass word for a vector in canvas units (y grows downwards, north is up)."""
    return COMPASS[round(math.degrees(math.atan2(dx, -dy)) / 45) % 8]


def _region(x, y, width, height):
    col = "west" if x < width / 3 else "east" if x > 2 * width / 3 else ""
    row = "north" if y < height / 3 else "south" if y > 2 * height / 3 else ""
    if not col and not row:
        return "centre of the map"
    return "-".join(p for p in (row, col) if p) + " of the map"


def _gap(a, b):
    ax0, ay0, ax1, ay1 = geometry_extent(a["geometry"])
    bx0, by0, bx1, by1 = geometry_extent(b["geometry"])
    return math.hypot(max(0, bx0 - ax1, ax0 - bx1), max(0, by0 - ay1, ay0 - by1))


def _area(feature):
    x0, y0, x1, y1 = geometry_extent(feature["geometry"])
    return max((x1 - x0) * (y1 - y0), 1)


def _length(points):
    return sum(math.dist(p, q) for p, q in zip(points, points[1:]))


def _place(feature, others, width, height):
    """One sentence fragment locating `feature`."""
    geometry = feature["geometry"]
    if geometry["shape"] == "polyline":
        a, b = geometry["points"][0], geometry["points"][-1]
        start, end = _region(*a, width, height), _region(*b, width, height)
        text = f"runs from the {start}" + ("" if start == end else f" to the {end}")
    else:
        x, y = _centre(feature)
        text = f"in the {_region(x, y, width, height)}"
        areas = [o for o in others if o["geometry"]["shape"] != "polyline"]
        if areas:
            anchor = min(areas, key=lambda o: (_gap(feature, o), math.dist((x, y), _centre(o)), o["id"]))
            ax, ay = _centre(anchor)
            near = _gap(feature, anchor) <= NEAR_FRACTION * min(width, height)
            text += f", {'immediately ' if near else ''}{_direction(x - ax, y - ay)} of {_name(anchor)}"
    side = min(width, height) * NEAR_FRACTION
    beside = sorted(o["label"] for o in others
                    if o["type"] in LINE_TYPES and feature["type"] not in LINE_TYPES
                    and _gap(feature, o) <= side)
    return text + (f"; beside {', '.join('the ' + b for b in beside)}" if beside else "")


def _describe_features(chart):
    width, height = chart["width"], chart["height"]
    features = chart["features"]
    lines = []
    for feature in features:
        others = [o for o in features if o is not feature]
        lines.append(f"- {feature['label']} ({_kind(feature)}): {_place(feature, others, width, height)}.")
    return lines


def _changed(old, new, width, height):
    """Phrases for how one feature differs between the two maps (empty when unchanged)."""
    out = []
    if (old["type"], old["label"]) != (new["type"], new["label"]):
        out.append(f"{old['label']} ({_kind(old)}) becomes {new['label']} ({_kind(new)})")
    og, ng = old["geometry"], new["geometry"]
    if og == ng:
        return out
    name = new["label"]
    if og["shape"] == "polyline" and ng["shape"] == "polyline":
        ratio = _length(ng["points"]) / (_length(og["points"]) or 1)
        verb = "extended" if ratio >= 1.2 else "shortened" if ratio <= 0.8 else "follows a different route"
        return out + [f"{name}: {verb}"]
    (ox, oy), (nx, ny) = _centre(old), _centre(new)
    if math.dist((ox, oy), (nx, ny)) > MOVE_FRACTION * min(width, height):
        out.append(f"{name}: moves from the {_region(ox, oy, width, height)} to the "
                   f"{_region(nx, ny, width, height)} (towards the {_direction(nx - ox, ny - oy)})")
    ratio = _area(new) / _area(old)
    if ratio >= RESIZE_RATIO:
        out.append(f"{name}: enlarged")
    elif ratio <= 1 / RESIZE_RATIO:
        out.append(f"{name}: reduced in size")
    return out


def describe_changes(first, second):
    old = {f["id"]: f for f in first["features"]}
    new = {f["id"]: f for f in second["features"]}
    width, height = first["width"], first["height"]
    lines = [f"Changes from \"{first['title']}\" to \"{second['title']}\":"]
    for fid, feature in old.items():
        if fid not in new:
            lines.append(f"- Removed: {feature['label']} ({_kind(feature)}), previously "
                         f"{_place(feature, [o for o in old.values() if o is not feature], width, height)}.")
    for fid, feature in new.items():
        if fid not in old:
            lines.append(f"- Added: {feature['label']} ({_kind(feature)}), "
                         f"{_place(feature, [o for o in new.values() if o is not feature], width, height)}.")
    same = []
    for fid, feature in old.items():
        if fid in new:
            phrases = _changed(feature, new[fid], width, height)
            lines += [f"- Changed: {p}." for p in phrases]
            if not phrases:
                same.append(feature["label"])
    if same:
        lines.append("- Unchanged: " + ", ".join(sorted(same)) + ".")
    return lines


def describe_maps(charts):
    out = []
    for i, chart in enumerate(charts, 1):
        scale = chart.get("scale")
        note = f" Scale bar: {scale['length']} canvas units = {scale['metres']} metres." if scale else ""
        out += [f"Map {i} of {len(charts)}: {chart['title']}. North is at the top of the map.{note}",
                *_describe_features(chart)]
    if len(charts) == 2:
        out += describe_changes(*charts)
    return "\n".join(out)
