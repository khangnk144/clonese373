"""Map checks: {chart_type, title, width, height, features[{id,type,label,geometry,label_at?}],
scale?{metres,length}}. North is always at the top of the canvas; geometry and label_at are in canvas units."""

from agent.writing.diagram_checks import ident, keys, num, text

LINE_TYPES = {"road", "path", "railway", "river"}
FEATURE_TYPES = LINE_TYPES | {
    "building", "house", "bridge", "sea", "lake", "beach", "park", "trees", "car_park", "field", "area",
}
MAP_REQUIRED = {"chart_type", "title", "width", "height", "features"}
MAP_OPTIONAL = {"scale"}
CANVAS_RANGE = (300, 1200)
GEOMETRY_KEYS = {
    "rect": {"shape", "x", "y", "w", "h"}, "circle": {"shape", "cx", "cy", "r"},
    "polygon": {"shape", "points"}, "polyline": {"shape", "points"},
}


def _points(points, minimum):
    if (not isinstance(points, list) or len(points) < minimum
            or not all(isinstance(p, list) and len(p) == 2 and all(num(v) for v in p) for p in points)):
        raise ValueError(f"Geometry needs at least {minimum} [x, y] points.")
    return points


def geometry_extent(geometry):
    """(min_x, min_y, max_x, max_y) of a validated geometry."""
    shape = geometry["shape"]
    if shape == "rect":
        return geometry["x"], geometry["y"], geometry["x"] + geometry["w"], geometry["y"] + geometry["h"]
    if shape == "circle":
        cx, cy, r = geometry["cx"], geometry["cy"], geometry["r"]
        return cx - r, cy - r, cx + r, cy + r
    xs, ys = zip(*geometry["points"])
    return min(xs), min(ys), max(xs), max(ys)


def _check_geometry(feature, width, height):
    geometry = feature["geometry"]
    shape = geometry.get("shape") if isinstance(geometry, dict) else None
    if shape not in GEOMETRY_KEYS or geometry.keys() != GEOMETRY_KEYS[shape]:
        raise ValueError("Map geometry must be a rect, circle, polygon or polyline with its own fields.")
    if (shape == "polyline") != (feature["type"] in LINE_TYPES):
        raise ValueError("Roads, paths, railways and rivers are polylines; other features are not.")
    if shape == "rect" and not all(num(geometry[k]) for k in "xywh") or (
            shape == "circle" and not all(num(geometry[k]) for k in ("cx", "cy", "r"))):
        raise ValueError("Map geometry values must be numbers.")
    if shape == "rect" and (geometry["w"] <= 0 or geometry["h"] <= 0):
        raise ValueError("A map rect needs positive w and h.")
    if shape == "circle" and geometry["r"] <= 0:
        raise ValueError("A map circle needs a positive r.")
    if shape in {"polygon", "polyline"}:
        _points(geometry["points"], 3 if shape == "polygon" else 2)
    x0, y0, x1, y1 = geometry_extent(geometry)
    if x0 < 0 or y0 < 0 or x1 > width or y1 > height:
        raise ValueError(f"Map feature {feature['id']!r} lies outside the {width}x{height} canvas.")


def _check_scale(chart):
    scale = chart.get("scale")
    if scale is None:
        return
    keys(scale, {"metres", "length"}, set(), "map scale")
    if not (num(scale["metres"]) and num(scale["length"]) and scale["metres"] > 0
            and 0 < scale["length"] <= chart["width"] / 2):
        raise ValueError("Map scale needs positive metres and a bar length up to half the canvas width.")


def check_map(chart):
    keys(chart, MAP_REQUIRED, MAP_OPTIONAL, "map")
    if chart["chart_type"] != "map" or not text(chart["title"], 120):
        raise ValueError("A map requires chart_type 'map' and a title.")
    width, height = chart["width"], chart["height"]
    if not all(isinstance(v, int) and not isinstance(v, bool) and CANVAS_RANGE[0] <= v <= CANVAS_RANGE[1]
               for v in (width, height)):
        raise ValueError(f"Map canvas size must be integers between {CANVAS_RANGE[0]} and {CANVAS_RANGE[1]}.")
    _check_scale(chart)
    features = chart["features"]
    if not isinstance(features, list) or not 2 <= len(features) <= 30:
        raise ValueError("A map needs 2-30 features.")
    seen = set()
    for feature in features:
        keys(feature, {"id", "type", "label", "geometry"}, {"label_at"}, "map feature")
        ident(feature["id"], "Map feature")
        if feature["id"] in seen:
            raise ValueError("Duplicate map feature id.")
        seen.add(feature["id"])
        if feature["type"] not in FEATURE_TYPES:
            raise ValueError(f"Unknown map feature type {feature['type']!r}.")
        if not text(feature["label"], 40):
            raise ValueError("Every map feature needs a label (<= 40 chars).")
        _check_geometry(feature, width, height)
        at = feature.get("label_at")
        if at is not None and not (_points([at], 1) and 0 <= at[0] <= width and 0 <= at[1] <= height):
            raise ValueError("Map label_at must be an [x, y] point inside the canvas.")
