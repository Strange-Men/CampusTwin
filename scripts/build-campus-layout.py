"""Build the CampusTwin M8 detailed campus replica and entrance-level navigation graph.

Inputs (hand-maintained):
  data/campus/m8/buildings.json  30 building footprints + tier/facade/entrance + scene features
  data/campus/m8/references.json 30-building public reference matrix
  data/campus/m8/navigation.json junctions, gates, road centrelines, links

Outputs:
  data/campus/derived/campus-buildings.json
  data/campus/derived/building-references.json
  data/campus/derived/entrances.csv
  data/campus/derived/roads.geojson
  data/campus/derived/campus.geojson
  data/campus/derived/transform.json
  data/campus/derived/buildings.csv
  frontend/public/campus/campus-layout.json
  backend/app/data/campus-navigation.json

The output is a presentation-grade schematic replica, not a survey. Pixel traces carry a
confidence grade (A/B/C). The builder is the only source of derived geometry: the backend
seed reads backend/app/data/campus-navigation.json, and the frontend reads campus-layout.json.
Run with ``--check`` to rebuild into a temporary directory and fail if committed outputs drift.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M8 = ROOT / "data" / "campus" / "m8"
DERIVED = ROOT / "data" / "campus" / "derived"
PUBLIC = ROOT / "frontend" / "public" / "campus"
BACKEND_DATA = ROOT / "backend" / "app" / "data"

PIXEL_WIDTH, PIXEL_HEIGHT = 4111, 4394
SITE_AREA_M2 = 500 * 666.6667  # 官渡校区约500亩
TRACK_AREA_M2 = 14619.0
LAT0, LON0 = 21.679490, 110.922573
M_PER_DEG_LAT = 110574.0
M_PER_DEG_LON = 103451.0
DISCLAIMER = "展示级示意复刻，非测绘成果"
VERSION = "0.9.0"
LOD = {"business": 3, "landmark": 2, "background": 1.5}
BUSINESS_ENTRANCE_IDS = (
    "nav-library",
    "nav-teaching",
    "nav-lab",
    "nav-sports",
    "nav-canteen",
    "nav-dorm",
)
ROAD_SAMPLE_SPACING_M = 20.0
ENTRANCE_NODE_OFFSET_M = 1.4
ENTRANCE_MARKER_OFFSET_M = 0.6


# --------------------------------------------------------------------------- geometry
def polygon_area(points: list[tuple[float, float]]) -> float:
    return abs(
        sum(
            points[i][0] * points[(i + 1) % len(points)][1]
            - points[(i + 1) % len(points)][0] * points[i][1]
            for i in range(len(points))
        )
        / 2
    )


def bbox_center(points: list[tuple[float, float]]) -> tuple[float, float]:
    xs = [p[0] for p in points]
    zs = [p[1] for p in points]
    return (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2


def centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    area = 0.0
    cx = cy = 0.0
    for i in range(len(points)):
        x0, z0 = points[i]
        x1, z1 = points[(i + 1) % len(points)]
        cross = x0 * z1 - x1 * z0
        area += cross
        cx += (x0 + x1) * cross
        cy += (z0 + z1) * cross
    area *= 0.5
    if not area:
        return bbox_center(points)
    return cx / (6 * area), cy / (6 * area)


def point_in_polygon(x: float, z: float, polygon: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(polygon) - 1
    for i in range(len(polygon)):
        xi, zi = polygon[i]
        xj, zj = polygon[j]
        if ((zi > z) != (zj > z)) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        j = i
    return inside


def point_on_segment(
    px: float, pz: float, ax: float, az: float, bx: float, bz: float, eps: float = 1e-7
) -> bool:
    dx, dz = bx - ax, bz - az
    length_sq = dx * dx + dz * dz
    if length_sq == 0:
        return math.hypot(px - ax, pz - az) <= eps
    t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / length_sq))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz)) <= eps


def _orient(ax: float, az: float, bx: float, bz: float, cx: float, cz: float) -> float:
    return (bx - ax) * (cz - az) - (bz - az) * (cx - ax)


def segments_intersect(a, b, c, d) -> bool:
    ax, az = a
    bx, bz = b
    cx, cz = c
    dx, dz = d
    o1 = _orient(ax, az, bx, bz, cx, cz)
    o2 = _orient(ax, az, bx, bz, dx, dz)
    o3 = _orient(cx, cz, dx, dz, ax, az)
    o4 = _orient(cx, cz, dx, dz, bx, bz)
    eps = 1e-9
    if ((o1 > eps and o2 < -eps) or (o1 < -eps and o2 > eps)) and (
        (o3 > eps and o4 < -eps) or (o3 < -eps and o4 > eps)
    ):
        return True
    if abs(o1) <= eps and point_on_segment(cx, cz, ax, az, bx, bz):
        return True
    if abs(o2) <= eps and point_on_segment(dx, dz, ax, az, bx, bz):
        return True
    if abs(o3) <= eps and point_on_segment(ax, az, cx, cz, dx, dz):
        return True
    if abs(o4) <= eps and point_on_segment(bx, bz, cx, cz, dx, dz):
        return True
    return False


def segment_hits_polygon(a, b, polygon: list[tuple[float, float]]) -> bool:
    if point_in_polygon(a[0], a[1], polygon) or point_in_polygon(b[0], b[1], polygon):
        return True
    for i in range(len(polygon)):
        if segments_intersect(a, b, polygon[i], polygon[(i + 1) % len(polygon)]):
            return True
    return False


def distance_point_segment(
    px: float, pz: float, ax: float, az: float, bx: float, bz: float
) -> float:
    dx, dz = bx - ax, bz - az
    length_sq = dx * dx + dz * dz
    if length_sq == 0:
        return math.hypot(px - ax, pz - az)
    t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / length_sq))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def closest_point_on_polygon(
    point: tuple[float, float], polygon: list[tuple[float, float]]
) -> tuple[tuple[float, float], int]:
    best = None
    px, pz = point
    for i in range(len(polygon)):
        ax, az = polygon[i]
        bx, bz = polygon[(i + 1) % len(polygon)]
        dx, dz = bx - ax, bz - az
        length_sq = dx * dx + dz * dz
        if length_sq == 0:
            candidate = (ax, az)
        else:
            t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / length_sq))
            candidate = (ax + t * dx, az + t * dz)
        distance = math.hypot(px - candidate[0], pz - candidate[1])
        if best is None or distance < best[0]:
            best = (distance, candidate, i)
    assert best is not None
    return best[1], best[2]


def outward_normal(polygon: list[tuple[float, float]], edge_index: int) -> tuple[float, float]:
    ax, az = polygon[edge_index]
    bx, bz = polygon[(edge_index + 1) % len(polygon)]
    dx, dz = bx - ax, bz - az
    length = math.hypot(dx, dz)
    if not length:
        return 0.0, 0.0
    nx, nz = dz / length, -dx / length
    mx, mz = (ax + bx) / 2, (az + bz) / 2
    cx, cz = centroid(polygon)
    if (mx - cx) * nx + (mz - cz) * nz < 0:
        nx, nz = -nx, -nz
    return nx, nz


def ellipse(cx: float, cz: float, rx: float, rz: float, n: int = 28) -> list:
    return [
        (cx + rx * math.cos(2 * math.pi * i / n), cz + rz * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


def sample_polyline(points: list[tuple[float, float]], spacing: float) -> list[tuple[float, float]]:
    samples = [points[0]]
    for a, b in zip(points, points[1:], strict=False):
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(1, math.ceil(length / spacing))
        for i in range(1, steps + 1):
            t = i / steps
            sample = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if math.hypot(sample[0] - samples[-1][0], sample[1] - samples[-1][1]) > 0.4:
                samples.append(sample)
    return samples


# --------------------------------------------------------------------------- inputs
def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def to_index(buildings_doc: dict) -> dict:
    buildings = buildings_doc["buildings"]
    tiers = {tier: sum(1 for b in buildings if b["tier"] == tier) for tier in LOD}
    if tiers != {"business": 6, "landmark": 8, "background": 16}:
        raise SystemExit(f"building tier counts are not 6/8/16: {tiers}")
    ids = [b["id"] for b in buildings]
    if len(ids) != 30 or len(set(ids)) != 30:
        raise SystemExit("buildings.json must contain exactly 30 unique buildings")
    for building in buildings:
        if building["tier"] == "business" and building["business_id"] != building["id"]:
            raise SystemExit(f"{building['id']}: business tier needs business_id")
        if building["tier"] != "business" and building["business_id"]:
            raise SystemExit(f"{building['id']}: static building must not carry business_id")
        if building["tier"] == "business" and building["nav_node_id"] not in BUSINESS_ENTRANCE_IDS:
            raise SystemExit(f"{building['id']}: business entrance ID not stable")
        if building["tier"] != "business" and building["nav_node_id"]:
            raise SystemExit(f"{building['id']}: static building must not own a nav ID")
    if {b["nav_node_id"] for b in buildings if b["tier"] == "business"} != set(
        BUSINESS_ENTRANCE_IDS
    ):
        raise SystemExit("the six stable business entrance IDs are not all present")
    return {b["id"]: b for b in buildings}


def validate_references(buildings: list[dict], references_doc: dict) -> tuple[dict, list[dict]]:
    refs = references_doc["references"]
    by_id = {ref["id"]: ref for ref in refs}
    if len(by_id) != len(refs):
        raise SystemExit("duplicate reference ids")
    missing = []
    coverage = {}
    for building in buildings:
        if not building.get("reference_ids"):
            missing.append(f"{building['id']}: no reference_ids")
            continue
        unique_urls = set()
        has_aerial = False
        for ref_id in building["reference_ids"]:
            ref = by_id.get(ref_id)
            if ref is None:
                missing.append(f"{building['id']}: unknown reference {ref_id}")
                continue
            if ref["building_id"] not in (None, building["id"]):
                missing.append(
                    f"{building['id']}: reference {ref_id} belongs to {ref['building_id']}"
                )
                continue
            unique_urls.add(ref["url"])
            if ref["source_type"] in {
                "official-aerial",
                "official-panorama",
                "news-aerial",
                "third-party-vr",
                "map-poi",
            }:
                has_aerial = True
        key = building["tier"] != "background"
        if key and len(unique_urls) < 2:
            missing.append(f"{building['id']}: key building needs 2 independent sources")
        if not has_aerial:
            missing.append(f"{building['id']}: needs an aerial/panorama/street reference")
        coverage[building["id"]] = {
            "name": building["name"],
            "tier": building["tier"],
            "independent_sources": len(unique_urls),
            "has_aerial_panorama_or_street": has_aerial,
        }
    if missing:
        raise SystemExit("reference coverage failed:\n  " + "\n  ".join(missing))
    return coverage, refs


# --------------------------------------------------------------------------- build
def build_model() -> dict[str, str]:
    buildings_doc = read_json(M8 / "buildings.json")
    references_doc = read_json(M8 / "references.json")
    navigation_doc = read_json(M8 / "navigation.json")
    building_by_id = to_index(buildings_doc)
    buildings = buildings_doc["buildings"]

    boundary_px = [tuple(point) for point in buildings_doc["boundary_px"]]
    site_area_px = polygon_area(boundary_px)
    scale = math.sqrt(SITE_AREA_M2 / site_area_px)
    ox, oz = bbox_center(boundary_px)
    anchor_px = (2369, 3932)

    def to_m(point) -> tuple[float, float]:
        return ((point[0] - ox) * scale, (point[1] - oz) * scale)

    def to_wgs(point) -> tuple[float, float]:
        x, z = to_m(point)
        anchor_x, anchor_z = to_m(anchor_px)
        return (
            LON0 + (x - anchor_x) / M_PER_DEG_LON,
            LAT0 - (z - anchor_z) / M_PER_DEG_LAT,
        )

    def meters_to_lonlat(x: float, z: float) -> tuple[float, float]:
        anchor_x, anchor_z = to_m(anchor_px)
        return (
            LON0 + (x - anchor_x) / M_PER_DEG_LON,
            LAT0 - (z - anchor_z) / M_PER_DEG_LAT,
        )

    # Convert buildings.
    features: list[dict] = []
    for building in buildings:
        polygon = [to_m(point) for point in building["polygon_px"]]
        center = centroid(polygon)
        xs = [p[0] for p in polygon]
        zs = [p[1] for p in polygon]
        lonlat = [to_wgs(point) for point in building["polygon_px"]]
        features.append(
            {
                "id": building["id"],
                "name": building["name"],
                "kind": "building",
                "tier": building["tier"],
                "lod": LOD[building["tier"]],
                "category": building["category"],
                "business_id": building["business_id"],
                "floors": building["floors"],
                "height_m": building["height_m"],
                "height_source": building["height_source"],
                "confidence": building["confidence"],
                "facade": building["facade"],
                "roof": building["roof"],
                "polygon": [[round(x, 2), round(z, 2)] for x, z in polygon],
                "lonlat": [[round(lon, 7), round(lat, 7)] for lon, lat in lonlat],
                "center": [round(center[0], 2), round(center[1], 2)],
                "bbox": {
                    "x": round((min(xs) + max(xs)) / 2, 2),
                    "z": round((min(zs) + max(zs)) / 2, 2),
                    "width": round(max(xs) - min(xs), 2),
                    "depth": round(max(zs) - min(zs), 2),
                },
                "reference_ids": building["reference_ids"],
                "notes": building["notes"],
                "source_id": "S1/S3/S15" if building["category"] != "生活服务" else "S1/S3",
                "entrance_px": building["entrance_px"],
                "entrance_source": building["entrance_source"],
                "nav_node_id": building["nav_node_id"],
            }
        )

    # Convert scene features.
    scene_features: list[dict] = []
    for scene in buildings_doc["scene"]:
        if scene.get("polygon_px"):
            polygon = [to_m(point) for point in scene["polygon_px"]]
            lonlat = [to_wgs(point) for point in scene["polygon_px"]]
        else:
            cx, cz, rx, rz = scene["ellipse_px"]
            points_px = ellipse(cx, cz, rx, rz)
            polygon = [to_m(point) for point in points_px]
            lonlat = [to_wgs(point) for point in points_px]
        center = centroid(polygon)
        xs = [p[0] for p in polygon]
        zs = [p[1] for p in polygon]
        scene_features.append(
            {
                "id": scene["id"],
                "name": scene["name"],
                "kind": scene["kind"],
                "tier": "scene",
                "lod": 0,
                "category": scene["category"],
                "business_id": "",
                "floors": 0,
                "height_m": scene["height_m"],
                "confidence": scene["confidence"],
                "polygon": [[round(x, 2), round(z, 2)] for x, z in polygon],
                "bbox": {
                    "x": round((min(xs) + max(xs)) / 2, 2),
                    "z": round((min(zs) + max(zs)) / 2, 2),
                    "width": round(max(xs) - min(xs), 2),
                    "depth": round(max(zs) - min(zs), 2),
                },
                "lonlat": [[round(lon, 7), round(lat, 7)] for lon, lat in lonlat],
                "center": [round(center[0], 2), round(center[1], 2)],
                "reference_ids": scene["reference_ids"],
                "source_id": scene["source_id"],
            }
        )

    # Obstacles used for every navigation edge.
    obstacles = [
        (feature["id"], feature["name"], [tuple(p) for p in feature["polygon"]])
        for feature in features
    ]
    obstacles += [
        (feature["id"], feature["name"], [tuple(p) for p in feature["polygon"]])
        for feature in scene_features
        if feature["kind"] == "water"
    ]

    def hits_any_obstacle(a, b, *, ignore: set[str] | None = None) -> str | None:
        for obstacle_id, name, polygon in obstacles:
            if ignore and obstacle_id in ignore:
                continue
            if segment_hits_polygon(a, b, polygon):
                return f"{obstacle_id} ({name})"
        return None

    def point_in_any_obstacle(point, *, ignore: set[str] | None = None) -> str | None:
        for obstacle_id, name, polygon in obstacles:
            if ignore and obstacle_id in ignore:
                continue
            if point_in_polygon(point[0], point[1], polygon):
                return f"{obstacle_id} ({name})"
        return None

    # Road centrelines.
    roads = []
    road_samples: dict[str, list[dict]] = {}
    for road in navigation_doc["roads_px"]:
        points = [to_m(point) for point in road["points_px"]]
        for a, b in zip(points, points[1:], strict=False):
            hit = hits_any_obstacle(a, b)
            if hit:
                raise SystemExit(f"road {road['id']} crosses {hit}")
        roads.append(
            {
                "id": road["id"],
                "name": road["name"],
                "points": [[round(x, 2), round(z, 2)] for x, z in points],
                "lonlat": [
                    [round(lon, 7), round(lat, 7)]
                    for lon, lat in (to_wgs(p) for p in road["points_px"])
                ],
            }
        )
        samples = sample_polyline(points, ROAD_SAMPLE_SPACING_M)
        sample_nodes = []
        for index, (x, z) in enumerate(samples):
            hit = point_in_any_obstacle((x, z))
            if hit:
                raise SystemExit(f"road {road['id']} sample {index} lies inside {hit}")
            sample_nodes.append(
                {
                    "id": f"road-{road['id']}-{index:03d}",
                    "name": f"{road['name']}节点{index + 1}",
                    "x": round(x, 2),
                    "z": round(z, 2),
                    "is_exit": False,
                    "building_id": None,
                    "kind": "road",
                }
            )
        road_samples[road["id"]] = sample_nodes

    # Navigation graph.
    nodes: dict[str, dict] = {}
    edges: dict[tuple[str, str], dict] = {}

    def add_node(node: dict) -> None:
        existing = nodes.get(node["id"])
        if existing:
            if (existing["x"], existing["z"]) != (node["x"], node["z"]):
                raise SystemExit(f"navigation node {node['id']} has conflicting coordinates")
            return
        nodes[node["id"]] = node

    def add_edge(start: str, end: str, accessible: bool = True, edge_id: str | None = None) -> None:
        if start == end:
            return
        key = (start, end)
        if key in edges:
            if accessible and not edges[key]["accessible"]:
                edges[key]["accessible"] = True
            return
        a, b = nodes[start], nodes[end]
        distance = round(math.hypot(a["x"] - b["x"], a["z"] - b["z"]), 2)
        if distance <= 0:
            raise SystemExit(f"zero-length navigation edge {start} -> {end}")
        edges[key] = {
            "id": edge_id or f"edge-{start}-{end}",
            "from": start,
            "to": end,
            "distance": distance,
            "accessible": accessible,
        }

    def add_link(a: str, b: str, accessible: bool = True) -> None:
        add_edge(a, b, accessible)
        add_edge(b, a, accessible)

    for node in navigation_doc["nodes"]:
        if node["id"] in nodes:
            raise SystemExit(f"duplicate source navigation node {node['id']}")
        add_node(
            {
                "id": node["id"],
                "name": node["name"],
                "x": round(float(node["x"]), 2),
                "z": round(float(node["z"]), 2),
                "is_exit": bool(node["is_exit"]),
                "building_id": None,
                "kind": "exit" if node["is_exit"] else "junction",
            }
        )

    source_links = [tuple(link) for link in navigation_doc["links"]]
    for start, end in source_links:
        if start not in nodes or end not in nodes:
            raise SystemExit(f"source link references missing node: {start} -> {end}")
        hit = hits_any_obstacle(
            (nodes[start]["x"], nodes[start]["z"]), (nodes[end]["x"], nodes[end]["z"])
        )
        if hit:
            raise SystemExit(f"source link {start} -> {end} crosses {hit}")
        add_link(start, end)

    for road_id, sample_nodes in road_samples.items():
        for node in sample_nodes:
            add_node(node)
        for a, b in zip(sample_nodes, sample_nodes[1:], strict=False):
            hit = hits_any_obstacle((a["x"], a["z"]), (b["x"], b["z"]))
            if hit:
                raise SystemExit(f"road {road_id} sample edge crosses {hit}")
            add_link(a["id"], b["id"])

    attach_exclude = set(navigation_doc["meta"].get("attach_exclude", []))
    backbone_ids = [
        node["id"]
        for node in nodes.values()
        if node["kind"] in {"exit", "junction"} and node["id"] not in attach_exclude
    ]
    for road_id, sample_nodes in road_samples.items():
        candidates = []
        for node in sample_nodes:
            for backbone_id in backbone_ids:
                backbone = nodes[backbone_id]
                distance = math.hypot(node["x"] - backbone["x"], node["z"] - backbone["z"])
                candidates.append((distance, node["id"], backbone_id))
        candidates.sort()
        attached = False
        for distance, sample_id, backbone_id in candidates:
            if distance > 120:
                break
            hit = hits_any_obstacle(
                (nodes[sample_id]["x"], nodes[sample_id]["z"]),
                (nodes[backbone_id]["x"], nodes[backbone_id]["z"]),
            )
            if hit:
                continue
            add_link(sample_id, backbone_id)
            attached = True
            break
        if not attached:
            raise SystemExit(f"road {road_id} has no safe connection to the navigation backbone")

    # Entrances: explicit points snap to the footprint boundary; background points are
    # inferred from the nearest safe road sample below.
    entrance_records: list[dict] = []

    def make_entrance_node(building: dict, boundary_point, normal) -> dict:
        marker = (
            boundary_point[0] + normal[0] * ENTRANCE_MARKER_OFFSET_M,
            boundary_point[1] + normal[1] * ENTRANCE_MARKER_OFFSET_M,
        )
        node_point = (
            boundary_point[0] + normal[0] * ENTRANCE_NODE_OFFSET_M,
            boundary_point[1] + normal[1] * ENTRANCE_NODE_OFFSET_M,
        )
        node_id = building["nav_node_id"] or f"ent-{building['id']}"
        return {
            "id": node_id,
            "name": f"{building['name']}入口",
            "x": round(node_point[0], 2),
            "z": round(node_point[1], 2),
            "is_exit": False,
            "building_id": building["business_id"] or None,
            "kind": "entrance",
            "marker": [round(marker[0], 2), round(marker[1], 2)],
            "boundary": [round(boundary_point[0], 2), round(boundary_point[1], 2)],
            "source": building["entrance_source"],
            "tier": building["tier"],
        }

    entrance_nodes: dict[str, dict] = {}
    for building in buildings:
        polygon = [tuple(p) for p in building_by_id[building["id"]]["polygon_px"]]
        polygon_m = [to_m(p) for p in polygon]
        if building["entrance_px"]:
            target = to_m(tuple(building["entrance_px"]))
        else:
            # Choose the boundary point whose outward spur to a road sample is safe.
            best = None
            for sample_nodes in road_samples.values():
                for sample in sample_nodes:
                    boundary_candidate, edge_candidate = closest_point_on_polygon(
                        (sample["x"], sample["z"]), polygon_m
                    )
                    normal_candidate = outward_normal(polygon_m, edge_candidate)
                    node_candidate = (
                        boundary_candidate[0] + normal_candidate[0] * ENTRANCE_NODE_OFFSET_M,
                        boundary_candidate[1] + normal_candidate[1] * ENTRANCE_NODE_OFFSET_M,
                    )
                    if point_in_any_obstacle(node_candidate):
                        continue
                    if hits_any_obstacle(node_candidate, (sample["x"], sample["z"])):
                        continue
                    distance = math.hypot(
                        sample["x"] - node_candidate[0],
                        sample["z"] - node_candidate[1],
                    )
                    if best is None or distance < best[0]:
                        best = (distance, boundary_candidate)
            if best is None:
                raise SystemExit(
                    f"{building['id']}: no safe road-facing boundary point for the entrance"
                )
            target = best[1]
        boundary_point, edge_index = closest_point_on_polygon(target, polygon_m)
        normal = outward_normal(polygon_m, edge_index)
        node = make_entrance_node(building, boundary_point, normal)
        # Push the node outward until it is outside every obstacle.
        for extra in (0.0, 1.5, 3.0, 5.0):
            candidate = (
                round(boundary_point[0] + normal[0] * (ENTRANCE_NODE_OFFSET_M + extra), 2),
                round(boundary_point[1] + normal[1] * (ENTRANCE_NODE_OFFSET_M + extra), 2),
            )
            if point_in_any_obstacle(candidate) is None:
                node["x"], node["z"] = candidate
                break
        else:
            raise SystemExit(f"{building['id']}: entrance node lies inside another obstacle")
        add_node(node)
        entrance_nodes[building["id"]] = node
        entrance_records.append(
            {
                "building": building,
                "node": node,
                "boundary": boundary_point,
                "marker": node["marker"],
            }
        )

    entrance_ids = {node["id"] for node in entrance_nodes.values()}
    connection_candidates = [node for node in nodes.values() if node["id"] not in entrance_ids]
    for record in entrance_records:
        node = record["node"]
        candidates = []
        for target in connection_candidates:
            distance = math.hypot(node["x"] - target["x"], node["z"] - target["z"])
            candidates.append((distance, target["id"]))
        candidates.sort()
        connected = None
        for limit in (90.0, 150.0):
            for distance, target_id in candidates:
                if distance > limit:
                    break
                target = nodes[target_id]
                hit = hits_any_obstacle((node["x"], node["z"]), (target["x"], target["z"]))
                if hit:
                    continue
                add_link(node["id"], target_id)
                connected = (target_id, distance)
                break
            if connected:
                break
        if not connected:
            raise SystemExit(f"{record['building']['id']}: no safe entrance connection")
        record["nearest_target"] = connected[0]
        record["distance_m"] = connected[1]

    # Legacy M7 links are kept in the API graph, disabled when they are not part of M8.
    legacy_links = [tuple(link) for link in navigation_doc.get("legacy_links", [])]
    active_pairs = {(edge["from"], edge["to"]) for edge in edges.values()}
    retired_ids: set[str] = set()
    for start, end in legacy_links:
        pair_active = (start, end) in active_pairs or (end, start) in active_pairs
        if pair_active:
            continue
        for a, b in ((start, end), (end, start)):
            add_edge(a, b, accessible=False)
            retired_ids.add(f"edge-{a}-{b}")

    for legacy_id in navigation_doc.get("legacy_assembly_edge_ids", []):
        entry_id = legacy_id.removeprefix("edge-").removesuffix("-assembly")
        if entry_id not in nodes or "nav-assembly" not in nodes:
            raise SystemExit(f"legacy assembly edge {legacy_id} references a missing entrance")
        add_edge(entry_id, "nav-assembly", accessible=False, edge_id=legacy_id)
        retired_ids.add(legacy_id)

    # Validate reachability and graph invariants.
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in nodes}
    for edge in edges.values():
        if edge["accessible"]:
            adjacency[edge["from"]].append(edge["to"])

    exit_ids = [node["id"] for node in nodes.values() if node["is_exit"]]
    if len(exit_ids) != 3:
        raise SystemExit(f"expected 3 exits, found {len(exit_ids)}")

    def reachable_from(start: str) -> set[str]:
        seen = {start}
        queue = [start]
        while queue:
            current = queue.pop()
            for nxt in adjacency.get(current, ()):
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        return seen

    per_exit = {exit_id: reachable_from(exit_id) for exit_id in exit_ids}
    all_reachable = set().union(*per_exit.values())
    unreachable = sorted(set(nodes) - all_reachable)
    if unreachable:
        raise SystemExit("unreachable navigation nodes: " + ", ".join(unreachable[:20]))
    for building_id, node in entrance_nodes.items():
        if building_id in building_by_id and building_by_id[building_id]["tier"] == "business":
            for exit_id, reached in per_exit.items():
                if node["id"] not in reached:
                    raise SystemExit(f"business entrance {node['id']} cannot reach {exit_id}")

    # D05 default: start must stay nav-grid-1-0 and the first step nav-grid-1-1.
    def shortest_path(start: str, goal: str) -> list[str]:
        import heapq

        queue = [(0.0, start, [start])]
        best = {start: 0.0}
        while queue:
            distance, current, path = heapq.heappop(queue)
            if current == goal:
                return path
            if distance > best.get(current, math.inf):
                continue
            for nxt in adjacency.get(current, ()):
                edge = edges[(current, nxt)]
                candidate = distance + edge["distance"]
                if candidate < best.get(nxt, math.inf) - 1e-9:
                    best[nxt] = candidate
                    heapq.heappush(queue, (candidate, nxt, path + [nxt]))
        return []

    d05_path = shortest_path("nav-grid-1-0", "nav-assembly")
    if len(d05_path) < 2 or d05_path[1] != "nav-grid-1-1":
        raise SystemExit(f"D05 default route changed at its first step: {d05_path[:3]}")

    # Validate no accessible edge crosses any building, east lake or west lake.
    problems = []
    for edge in edges.values():
        if not edge["accessible"]:
            continue
        a = (nodes[edge["from"]]["x"], nodes[edge["from"]]["z"])
        b = (nodes[edge["to"]]["x"], nodes[edge["to"]]["z"])
        hit = hits_any_obstacle(a, b)
        if hit:
            problems.append(f"{edge['id']} crosses {hit}")
    if problems:
        raise SystemExit("accessible navigation edges cross obstacles:\n  " + "\n  ".join(problems))

    # Entrance endpoint lands within 2 m of its marker.
    for record in entrance_records:
        node, marker = record["node"], record["marker"]
        if math.hypot(node["x"] - marker[0], node["z"] - marker[1]) > 2.0:
            raise SystemExit(
                f"{record['building']['id']}: entrance endpoint is over 2 m from marker"
            )

    coverage, refs = validate_references(buildings, references_doc)

    # Attach entrance data to features.
    for feature in features:
        record = next(r for r in entrance_records if r["building"]["id"] == feature["id"])
        node = record["node"]
        lon, lat = meters_to_lonlat(node["marker"][0], node["marker"][1])
        feature["entrance"] = {
            "node_id": node["id"],
            "x": node["marker"][0],
            "z": node["marker"][1],
            "lon": round(lon, 7),
            "lat": round(lat, 7),
            "source": node["source"],
            "tier": node["tier"],
        }
    for feature in scene_features:
        feature["entrance"] = None

    # Layout labels: 8 building landmarks + 4 scene landmarks; business labels come from API.
    landmark_ids = [b["id"] for b in buildings if b["tier"] == "landmark"]
    background_ids = [b["id"] for b in buildings if b["tier"] == "background"]
    scene_label_ids = ["south-gate", "east-lake", "west-lake", "track"]
    label_features = {f["id"]: f for f in features + scene_features}
    labels = []
    for label_id in landmark_ids + scene_label_ids:
        feature = label_features[label_id]
        label = {
            "id": label_id,
            "name": feature["name"],
            "x": feature["center"][0],
            "z": feature["center"][1],
            "y": (
                feature["height_m"] + 6
                if feature["kind"] == "building"
                else feature["height_m"] + 5
            ),
            "tier": feature["tier"],
        }
        labels.append(label)

    # Core derived documents.
    transform = {
        "disclaimer": DISCLAIMER,
        "source_image": "data/campus/raw/plan/guandu-plan-2020-p2.jpg",
        "pixel_space": [PIXEL_WIDTH, PIXEL_HEIGHT],
        "scale_m_per_px": round(scale, 6),
        "origin_px": [round(ox, 2), round(oz, 2)],
        "rotation_deg": 0.0,
        "axes": {"+X": "东", "+Y": "上", "+Z": "南", "unit": "米"},
        "method": "从2020官方平面图逐点描图；以校区约500亩面积标定比例尺，以北为上（旋转0°）",
        "checks": {
            "site_area_target_m2": round(SITE_AREA_M2, 0),
            "site_area_measured_m2": round(site_area_px * scale * scale, 0),
            "site_area_residual_pct": round(
                (site_area_px * scale * scale / SITE_AREA_M2 - 1) * 100, 2
            ),
            "track_area_target_m2": TRACK_AREA_M2,
            "track_area_measured_m2": round(
                math.pi
                * (
                    max(p[0] for p in label_features["track"]["polygon"])
                    - min(p[0] for p in label_features["track"]["polygon"])
                )
                / 2
                * (
                    max(p[1] for p in label_features["track"]["polygon"])
                    - min(p[1] for p in label_features["track"]["polygon"])
                )
                / 2,
                0,
            ),
        },
        "anchor_wgs84": {"lat": LAT0, "lon": LON0, "feature": "south-gate"},
        "residual_note": "控制点为同一描图源的自洽配准，不构成测绘精度；残差仅为比例校验。",
    }
    transform["checks"]["track_area_residual_pct"] = round(
        (transform["checks"]["track_area_measured_m2"] / TRACK_AREA_M2 - 1) * 100, 2
    )

    campus_buildings = {
        "meta": {
            "version": VERSION,
            "disclaimer": DISCLAIMER,
            "source": "data/campus/m8/buildings.json + references.json + navigation.json",
            "tiers": {"business": 6, "landmark": 8, "background": 16, "scene": 4},
            "note": "30 栋建筑按 tier 分层；场景地标单独增强，不占 30 栋 LOD 配额。",
        },
        "boundary": [[round(x, 2), round(z, 2)] for x, z in (to_m(p) for p in boundary_px)],
        "buildings": features,
        "scene": scene_features,
        "roads": roads,
        "references": {
            "by_building": coverage,
            "missing": [],
        },
    }

    reference_output = dict(references_doc)
    reference_output["coverage"] = {
        "total_buildings": len(buildings),
        "key_with_two_sources": sum(
            1
            for key, value in coverage.items()
            if value["tier"] != "background" and value["independent_sources"] >= 2
        ),
        "background_with_aerial": sum(
            1
            for value in coverage.values()
            if value["tier"] == "background" and value["has_aerial_panorama_or_street"]
        ),
        "missing": [],
        "by_building": coverage,
    }

    roads_geojson = {
        "type": "FeatureCollection",
        "name": "campus-guandu-roads",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "properties": {"disclaimer": DISCLAIMER, "version": VERSION},
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": road["lonlat"]},
                "properties": {
                    "id": road["id"],
                    "name": road["name"],
                    "kind": "road",
                    "confidence": "C",
                },
            }
            for road in roads
        ],
    }

    campus_geojson = {
        "type": "FeatureCollection",
        "name": "campus-guandu-replica",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "properties": {
            "disclaimer": DISCLAIMER,
            "version": VERSION,
            "scale_m_per_px": round(scale, 6),
            "origin_px": [round(ox, 2), round(oz, 2)],
            "anchor": {"lat": LAT0, "lon": LON0, "feature": "south-gate"},
        },
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[*feature["lonlat"], feature["lonlat"][0]]],
                },
                "properties": {
                    "id": feature["id"],
                    "name": feature["name"],
                    "kind": feature["kind"],
                    "tier": feature["tier"],
                    "lod": feature["lod"],
                    "category": feature["category"],
                    "source_id": feature["source_id"],
                    "confidence": feature["confidence"],
                    "floors": feature["floors"] or None,
                    "height_m": feature["height_m"],
                    "business_id": feature["business_id"] or None,
                },
            }
            for feature in features + scene_features
        ]
        + [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[*[to_wgs(p) for p in boundary_px], to_wgs(boundary_px[0])]],
                },
                "properties": {
                    "id": "campus-boundary",
                    "name": "官渡校区边界（示意）",
                    "kind": "boundary",
                    "tier": "scene",
                    "lod": 0,
                    "category": "校园边界",
                    "source_id": "S1/S8",
                    "confidence": "C",
                    "floors": None,
                    "height_m": 0,
                    "business_id": None,
                },
            },
            {
                "type": "Feature",
                "geometry": {
                    "type": "MultiLineString",
                    "coordinates": [road["lonlat"] for road in roads],
                },
                "properties": {
                    "id": "campus-roads",
                    "name": "校园主干道（示意）",
                    "kind": "road",
                    "tier": "scene",
                    "lod": 0,
                    "category": "道路",
                    "source_id": "S1",
                    "confidence": "C",
                    "floors": None,
                    "height_m": 0,
                    "business_id": None,
                },
            },
        ],
    }

    layout = {
        "meta": {
            "disclaimer": DISCLAIMER,
            "version": VERSION,
            "scale_m_per_px": round(scale, 6),
            "origin_px": [round(ox, 2), round(oz, 2)],
            "anchor": {"lat": LAT0, "lon": LON0},
            "note": (
                "静态视觉层；业务数据仍由 API 提供。"
                "导航统一使用 /api/v1/navigation，本文件不再包含 navigation 字段。"
            ),
            "layers": {
                "business": [b["id"] for b in buildings if b["tier"] == "business"],
                "landmark": landmark_ids,
                "background": background_ids,
                "scene": scene_label_ids,
            },
        },
        "boundary": [[round(x, 2), round(z, 2)] for x, z in (to_m(p) for p in boundary_px)],
        "roads": [
            {"id": road["id"], "name": road["name"], "points": road["points"]} for road in roads
        ],
        "features": features + scene_features,
        "labels": labels,
        "camera_presets": [
            {
                "id": "south-axis",
                "label": "南门轴线",
                "position": [86, 45, 520],
                "target": [30, 10, 180],
            },
            {
                "id": "library-westlake",
                "label": "图书馆—西湖",
                "position": [180, 90, 480],
                "target": [-45, 8, 230],
            },
            {
                "id": "track-east-dorm",
                "label": "田径场—东区宿舍",
                "position": [-250, 150, 120],
                "target": [90, 0, -140],
            },
        ],
    }

    # Backend navigation file.
    output_nodes = []
    for node in sorted(nodes.values(), key=lambda item: item["id"]):
        output_nodes.append(
            {
                "id": node["id"],
                "name": node["name"],
                "x": node["x"],
                "z": node["z"],
                "is_exit": node["is_exit"],
                "building_id": node["building_id"],
                "kind": node["kind"],
            }
        )
    output_edges = []
    for edge in sorted(edges.values(), key=lambda item: item["id"]):
        output_edges.append(
            {
                "id": edge["id"],
                "from_node_id": edge["from"],
                "to_node_id": edge["to"],
                "distance": edge["distance"],
                "accessible": edge["accessible"],
            }
        )
    navigation_output = {
        "meta": {
            "version": "m8-1",
            "unit": "m",
            "disclaimer": DISCLAIMER,
            "source": (
                "scripts/build-campus-layout.py <- data/campus/m8/{buildings,navigation}.json"
            ),
            "business_entrance_ids": list(BUSINESS_ENTRANCE_IDS),
            "d05_default_start_id": "nav-grid-1-0",
            "d05_assembly_ids": ["nav-assembly", "nav-west-assembly", "nav-east-assembly"],
            "legacy_assembly_edge_ids": sorted(navigation_doc.get("legacy_assembly_edge_ids", [])),
        },
        "nodes": output_nodes,
        "edges": output_edges,
        "retired_edge_ids": sorted(retired_ids),
        "checks": {
            "buildings": len(features),
            "entrances": len(entrance_records),
            "static_entrances": sum(
                1 for record in entrance_records if record["building"]["tier"] != "business"
            ),
            "road_nodes": sum(len(samples) for samples in road_samples.values()),
            "nodes": len(nodes),
            "edges": len(edges),
            "accessible_edges": sum(1 for edge in edges.values() if edge["accessible"]),
        },
    }

    # CSV outputs.
    buildings_csv = io.StringIO()
    writer = csv.writer(buildings_csv, lineterminator="\n")
    writer.writerow(
        [
            "id",
            "name",
            "tier",
            "category",
            "business_id",
            "floors",
            "height_m",
            "x",
            "z",
            "width",
            "depth",
            "rotation",
            "source_id",
            "confidence",
        ]
    )
    for feature in features + [f for f in scene_features if f["kind"] == "sports"]:
        writer.writerow(
            [
                feature["id"],
                feature["name"],
                feature["tier"],
                feature["category"],
                feature["business_id"],
                feature["floors"] or "",
                feature["height_m"],
                feature["bbox"]["x"],
                feature["bbox"]["z"],
                feature["bbox"]["width"],
                feature["bbox"]["depth"],
                0,
                feature["source_id"],
                feature["confidence"],
            ]
        )

    entrances_csv = io.StringIO()
    writer = csv.writer(entrances_csv, lineterminator="\n")
    writer.writerow(
        [
            "building_id",
            "name",
            "tier",
            "node_id",
            "business_id",
            "x",
            "z",
            "lon",
            "lat",
            "entrance_source",
            "nearest_node",
            "distance_to_nearest_m",
            "confidence",
        ]
    )
    for record in entrance_records:
        building = record["building"]
        node = record["node"]
        lon, lat = meters_to_lonlat(node["marker"][0], node["marker"][1])
        writer.writerow(
            [
                building["id"],
                building["name"],
                building["tier"],
                node["id"],
                building["business_id"],
                node["marker"][0],
                node["marker"][1],
                round(lon, 7),
                round(lat, 7),
                node["source"],
                record["nearest_target"],
                round(record["distance_m"], 2),
                building["confidence"],
            ]
        )

    outputs = {
        "data/campus/derived/campus-buildings.json": json.dumps(
            campus_buildings, ensure_ascii=False, indent=2
        )
        + "\n",
        "data/campus/derived/building-references.json": json.dumps(
            reference_output, ensure_ascii=False, indent=2
        )
        + "\n",
        "data/campus/derived/roads.geojson": json.dumps(roads_geojson, ensure_ascii=False, indent=2)
        + "\n",
        "data/campus/derived/campus.geojson": json.dumps(
            campus_geojson, ensure_ascii=False, indent=2
        )
        + "\n",
        "data/campus/derived/transform.json": json.dumps(transform, ensure_ascii=False, indent=2)
        + "\n",
        "data/campus/derived/buildings.csv": buildings_csv.getvalue(),
        "data/campus/derived/entrances.csv": entrances_csv.getvalue(),
        "frontend/public/campus/campus-layout.json": json.dumps(
            layout, ensure_ascii=False, indent=2
        )
        + "\n",
        "backend/app/data/campus-navigation.json": json.dumps(
            navigation_output, ensure_ascii=False, indent=2
        )
        + "\n",
    }

    print(
        f"scale={scale:.6f} m/px origin=({ox:.1f},{oz:.1f}) "
        f"buildings={len(features)} entrances={len(entrance_records)} "
        f"nodes={len(nodes)} edges={len(edges)} accessible="
        f"{sum(1 for edge in edges.values() if edge['accessible'])}"
    )
    print(
        "tiers business=6 landmark=8 background=16 scene=4; "
        f"D05 path={d05_path[:4]}... length={len(d05_path)}"
    )
    print(
        "reference coverage: key>=2="
        f"{reference_output['coverage']['key_with_two_sources']}/14 "
        f"background aerials={reference_output['coverage']['background_with_aerial']}/16"
    )
    return outputs


# --------------------------------------------------------------------------- output
def write_outputs(outputs: dict[str, str], target_root: Path) -> None:
    for relative, content in outputs.items():
        path = target_root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")


def compare_outputs(outputs: dict[str, str]) -> list[str]:
    problems = []
    for relative, content in outputs.items():
        path = ROOT / relative
        if not path.exists():
            problems.append(f"missing committed output: {relative}")
            continue
        existing = path.read_text(encoding="utf-8")
        if path.suffix in {".json", ".geojson"}:
            try:
                if json.loads(existing) != json.loads(content):
                    problems.append(f"JSON drift: {relative}")
            except json.JSONDecodeError as error:
                problems.append(f"invalid JSON: {relative}: {error}")
        elif existing.replace("\r\n", "\n") != content.replace("\r\n", "\n"):
            problems.append(f"text drift: {relative}")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the M8 campus replica layout")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Rebuild into a temporary directory and fail when committed outputs drift",
    )
    args = parser.parse_args()
    outputs = build_model()
    if args.check:
        with tempfile.TemporaryDirectory() as directory:
            write_outputs(outputs, Path(directory))
        problems = compare_outputs(outputs)
        if problems:
            print("M8 layout drift detected:", file=sys.stderr)
            for problem in problems:
                print("  " + problem, file=sys.stderr)
            raise SystemExit(1)
        print("M8 layout check passed; committed outputs match the builder.")
        return
    write_outputs(outputs, ROOT)
    print(f"wrote {len(outputs)} outputs")


if __name__ == "__main__":
    main()
