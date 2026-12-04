"""Build the CampusTwin campus replica layout from public reference material.

Input: hand-traced pixel coordinates read from the official 2020 Guandu campus plan
(https://www.gdupt.edu.cn/info/1026/23185.htm), cross-checked against the campus aerial
photos. Output: WGS84 GeoJSON, CSV, transform metadata and the frontend layout JSON.

The output is a presentation-grade schematic replica, not a survey. Pixel traces carry a
confidence grade (A/B/C); figures that could not be located in public sources are omitted
rather than guessed.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "campus" / "derived"
PUBLIC = ROOT / "frontend" / "public" / "campus"

PIXEL_WIDTH, PIXEL_HEIGHT = 4111, 4394
SITE_AREA_M2 = 500 * 666.6667  # 官渡校区约500亩
TRACK_AREA_M2 = 14619.0  # 体育学院：田径运动场（含足球场）
LAT0, LON0 = 21.679490, 110.922573  # 高德地图官渡校区 POI 坐标（南门附近）
M_PER_DEG_LAT = 110574.0
M_PER_DEG_LON = 103451.0

DISCLAIMER = "展示级示意复刻，非测绘成果"

# Boundary traced on the 2020 official campus plan (pixel space of the source image).
BOUNDARY_PX = [
    (873, 188),
    (729, 928),
    (586, 2321),
    (619, 3315),
    (663, 3857),
    (3448, 3757),
    (3315, 1989),
    (3249, 343),
]

# Internal roads as centre lines (pixel space).
ROADS_PX = [
    ("road-guandu", "官渡路", [(663, 3857), (1500, 3830), (2400, 3810), (3448, 3757)]),
    ("road-dayuan", "大园路", [(873, 188), (1800, 235), (2600, 290), (3249, 343)]),
    ("road-guanghua", "光华路", [(3249, 343), (3280, 1000), (3360, 2200), (3448, 3757)]),
    ("road-south", "南横路", [(1100, 2415), (1980, 2400), (2620, 2385), (3150, 2370)]),
    ("road-middle", "中横路", [(1150, 1600), (1980, 1570), (2620, 1550), (3050, 1530)]),
    ("road-north", "北横路", [(1050, 575), (1800, 600), (2620, 625), (3150, 640)]),
    ("road-east-gate", "东门路", [(2620, 995), (2900, 990), (3320, 985)]),
    ("road-central", "中干道", [(1990, 600), (1990, 1570), (1990, 2400), (1990, 3300)]),
    ("road-east", "东干道", [(2620, 660), (2620, 2100), (2680, 2350)]),
    ("road-west", "西干道", [(1420, 2300), (1360, 2800), (1250, 3300), (1210, 3550)]),
]


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ellipse(cx: float, cy: float, rx: float, ry: float, n: int = 12) -> list[tuple[float, float]]:
    return [
        (cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n))
        for i in range(n)
    ]


# id, name, kind, category, polygon, floors, height, confidence, source, business_id
FEATURES = [
    # Six business buildings (rendered from the API; footprint kept for the base layer).
    (
        "bld-library",
        "图书馆",
        "building",
        "文化学习",
        rect(1533, 2497, 1940, 2739),
        5,
        19,
        "B",
        "S1",
        "bld-library",
    ),
    (
        "bld-teaching",
        "第一教学楼",
        "building",
        "教学科研",
        rect(2110, 2877, 2671, 3311),
        6,
        24,
        "B",
        "S1",
        "bld-teaching",
    ),
    (
        "bld-lab",
        "学科实验楼",
        "building",
        "教学科研",
        rect(2550, 3542, 3007, 3878),
        6,
        24,
        "B",
        "S1",
        "bld-lab",
    ),
    (
        "bld-sports",
        "体育馆",
        "building",
        "文体活动",
        rect(2030, 2175, 2290, 2345),
        2,
        14,
        "B",
        "S1",
        "bld-sports",
    ),
    (
        "bld-canteen",
        "第一食堂",
        "building",
        "生活服务",
        rect(840, 1865, 1210, 2215),
        3,
        13,
        "B",
        "S1",
        "bld-canteen",
    ),
    (
        "bld-dorm",
        "学生宿舍一区",
        "building",
        "生活服务",
        rect(1370, 1715, 1815, 2075),
        7,
        23,
        "B",
        "S1",
        "bld-dorm",
    ),
    # Landmark layer
    (
        "tech-hall",
        "科技会堂",
        "building",
        "文体活动",
        rect(2150, 1610, 2400, 1740),
        2,
        13,
        "C",
        "S1",
        "",
    ),
    (
        "tech-building",
        "科技楼",
        "building",
        "教学科研",
        rect(2150, 1740, 2490, 2070),
        6,
        25,
        "C",
        "S1",
        "",
    ),
    (
        "office-complex",
        "综合办公楼",
        "building",
        "行政办公",
        rect(2325, 2205, 2665, 2325),
        8,
        31,
        "C",
        "S1",
        "",
    ),
    (
        "teaching-2",
        "第二教学楼",
        "building",
        "教学科研",
        rect(1373, 3141, 1907, 3509),
        5,
        20,
        "B",
        "S1",
        "",
    ),
    (
        "secondary-school",
        "中专楼",
        "building",
        "教学科研",
        rect(1384, 2943, 1962, 3009),
        4,
        15,
        "B",
        "S1",
        "",
    ),
    # Background layer
    (
        "canteen-2",
        "第二食堂",
        "building",
        "生活服务",
        rect(1976, 373, 2244, 520),
        2,
        10,
        "C",
        "S1",
        "",
    ),
    (
        "canteen-4",
        "第四食堂",
        "building",
        "生活服务",
        rect(595, 1915, 830, 2165),
        2,
        9,
        "C",
        "S1",
        "",
    ),
    (
        "dorm-2",
        "学生宿舍二区",
        "building",
        "生活服务",
        rect(1006, 2188, 1260, 2398),
        6,
        20,
        "C",
        "S1",
        "",
    ),
    (
        "dorm-3",
        "学生宿舍三区",
        "building",
        "生活服务",
        rect(1036, 347, 1472, 678),
        6,
        20,
        "C",
        "S1",
        "",
    ),
    (
        "dorm-4",
        "学生宿舍四区",
        "building",
        "生活服务",
        rect(625, 1500, 1205, 1840),
        6,
        20,
        "C",
        "S1",
        "",
    ),
    (
        "dorm-5",
        "学生宿舍五区",
        "building",
        "生活服务",
        rect(2759, 2261, 3089, 2541),
        6,
        20,
        "C",
        "S1",
        "",
    ),
    (
        "staff-dorm",
        "教工宿舍区",
        "building",
        "生活服务",
        rect(2420, 530, 3249, 928),
        5,
        16,
        "C",
        "S1",
        "",
    ),
    (
        "staff-18",
        "教工18栋",
        "building",
        "生活服务",
        rect(1566, 415, 1866, 478),
        5,
        16,
        "C",
        "S1",
        "",
    ),
    (
        "dorm-3d",
        "学生宿舍三区D栋",
        "building",
        "生活服务",
        rect(1587, 515, 1892, 578),
        5,
        16,
        "C",
        "S1",
        "",
    ),
    (
        "construction-lab",
        "建工实验楼",
        "building",
        "教学科研",
        rect(1850, 1030, 2102, 1087),
        3,
        12,
        "C",
        "S1",
        "",
    ),
    (
        "staff-7",
        "教工7栋",
        "building",
        "生活服务",
        rect(2144, 1003, 2286, 1066),
        5,
        16,
        "C",
        "S1",
        "",
    ),
    (
        "computer-college",
        "计算机学院楼",
        "building",
        "教学科研",
        rect(1175, 2464, 1329, 2607),
        5,
        18,
        "C",
        "S1",
        "",
    ),
    (
        "computer-lab-1",
        "计算机学院实验楼",
        "building",
        "教学科研",
        rect(982, 2668, 1263, 2717),
        3,
        12,
        "C",
        "S1",
        "",
    ),
    (
        "computer-lab-2",
        "计算机学院实验楼",
        "building",
        "教学科研",
        rect(982, 2849, 1263, 2893),
        3,
        12,
        "C",
        "S1",
        "",
    ),
    (
        "office-1",
        "办公楼",
        "building",
        "行政办公",
        rect(2066, 2502, 2198, 2552),
        4,
        14,
        "C",
        "S1",
        "",
    ),
    (
        "office-2",
        "办公楼",
        "building",
        "行政办公",
        rect(2099, 2585, 2237, 2629),
        4,
        14,
        "C",
        "S1",
        "",
    ),
    (
        "office-3",
        "办公楼",
        "building",
        "行政办公",
        rect(2088, 2673, 2220, 2717),
        4,
        14,
        "C",
        "S1",
        "",
    ),
    (
        "office-4",
        "办公楼",
        "building",
        "行政办公",
        rect(2110, 2772, 2248, 2816),
        4,
        14,
        "C",
        "S1",
        "",
    ),
    (
        "maintenance",
        "维修与能源管理中心",
        "building",
        "后勤保障",
        rect(2660, 2882, 2792, 2970),
        2,
        8,
        "C",
        "S1",
        "",
    ),
    # Sports fields
    (
        "track",
        "田径场",
        "sports",
        "体育运动",
        ellipse(1442, 1216, 304, 442),
        0,
        0.4,
        "B",
        "S1/S9",
        "",
    ),
    (
        "basketball",
        "篮球场",
        "sports",
        "体育运动",
        rect(1787, 678, 2265, 961),
        0,
        0.4,
        "B",
        "S1/S9",
        "",
    ),
    (
        "sports-field",
        "运动场",
        "sports",
        "体育运动",
        rect(1746, 1337, 2409, 1525),
        0,
        0.4,
        "B",
        "S1",
        "",
    ),
    ("pool", "游泳池", "water", "体育运动", rect(2960, 1645, 3120, 1890), 0, 0.2, "B", "S1/S9", ""),
    # Water bodies
    ("east-lake", "东湖", "water", "景观水系", rect(2670, 1640, 2970, 2100), 0, 0.0, "B", "S1", ""),
    ("west-lake", "西湖", "water", "景观水系", rect(1703, 3669, 2011, 3856), 0, 0.0, "B", "S1", ""),
    # Gates
    ("south-gate", "南门", "gate", "校门", rect(2275, 3905, 2462, 3960), 0, 6, "B", "S1", ""),
    ("east-gate", "东门", "gate", "校门", rect(3280, 820, 3400, 900), 0, 6, "B", "S1/S12", ""),
    ("west-gate", "西门", "gate", "校门", rect(1195, 3260, 1245, 3300), 0, 6, "B", "S1", ""),
]

# Outdoor navigation graph in metres. Six business entrances, three gates, nine road
# junctions and two plaza junctions: 20 nodes. The graph is schematic; it is validated
# against the business footprints and the two lakes, not against every background block.
NAV_NODES = [
    # id, name, x, z, is_exit
    ("nav-assembly", "南门集合点", 67.0, 363.0, True),
    ("nav-west-assembly", "西门集合点", -151.0, 239.0, True),
    ("nav-east-assembly", "东门集合点", 251.0, -221.0, True),
    ("nav-library", "图书馆入口", -53.0, 137.0, False),
    ("nav-teaching", "第一教学楼入口", 71.0, 249.0, False),
    ("nav-lab", "学科实验楼入口", 99.0, 320.0, False),
    ("nav-sports", "体育馆入口", 27.0, 66.0, False),
    ("nav-canteen", "第一食堂入口", -150.0, 10.0, False),
    ("nav-dorm", "学生宿舍一区入口", -34.0, -20.0, False),
    ("nav-south-plaza", "南门广场路口", 64.0, 296.0, False),
    ("nav-east-plaza", "东侧广场路口", 146.0, 252.0, False),
    ("nav-grid-0-0", "西环北路口", -140.0, 180.0, False),
    ("nav-grid-0-1", "西环南路口", -120.0, 70.0, False),
    ("nav-grid-0-2", "西连接路口", -70.0, 170.0, False),
    ("nav-grid-1-0", "中轴北路口", -7.0, -190.0, False),
    ("nav-grid-1-1", "中轴中路口", -7.0, -84.0, False),
    ("nav-grid-1-2", "中轴南路口", -7.0, 160.0, False),
    ("nav-grid-2-0", "东环北路口", 215.0, -160.0, False),
    ("nav-grid-2-1", "东环中路口", 215.0, 130.0, False),
    ("nav-grid-2-2", "东环南路口", 215.0, 300.0, False),
]

# Undirected edge pairs; the builder adds both directions. Distances are computed.
NAV_EDGES = [
    ("nav-assembly", "nav-south-plaza"),
    ("nav-south-plaza", "nav-teaching"),
    ("nav-south-plaza", "nav-lab"),
    ("nav-south-plaza", "nav-east-plaza"),
    ("nav-south-plaza", "nav-grid-0-2"),
    ("nav-east-plaza", "nav-grid-2-2"),
    ("nav-grid-2-2", "nav-grid-2-1"),
    ("nav-grid-2-1", "nav-grid-2-0"),
    ("nav-grid-2-0", "nav-east-assembly"),
    ("nav-grid-2-1", "nav-grid-1-2"),
    ("nav-grid-1-2", "nav-grid-1-1"),
    ("nav-grid-1-1", "nav-grid-1-0"),
    ("nav-grid-1-2", "nav-grid-0-2"),
    ("nav-grid-0-2", "nav-grid-0-0"),
    ("nav-grid-0-0", "nav-west-assembly"),
    ("nav-grid-0-0", "nav-grid-0-1"),
    ("nav-grid-0-1", "nav-canteen"),
    ("nav-grid-0-2", "nav-library"),
    ("nav-grid-1-2", "nav-sports"),
    ("nav-grid-1-1", "nav-dorm"),
]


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
    ys = [p[1] for p in points]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    area = 0.0
    cx = cy = 0.0
    for i in range(len(points)):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % len(points)]
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    area *= 0.5
    return cx / (6 * area), cy / (6 * area)


def segment_hits_rect(a, b, rect_pts) -> bool:
    """Liang–Barsky style clip of segment a-b against an axis-aligned rect given by 4 points."""
    xs = [p[0] for p in rect_pts]
    ys = [p[1] for p in rect_pts]
    xmin, xmax, zmin, zmax = min(xs), max(xs), min(ys), max(ys)
    low, high = 0.0, 1.0
    for origin, delta, minimum, maximum in (
        (a[0], b[0] - a[0], xmin, xmax),
        (a[1], b[1] - a[1], zmin, zmax),
    ):
        if not delta:
            if not minimum <= origin <= maximum:
                return False
        else:
            enter, leave = sorted(((minimum - origin) / delta, (maximum - origin) / delta))
            low, high = max(low, enter), min(high, leave)
            if low > high:
                return False
    return True


def main() -> None:
    DERIVED.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)

    site_area_px = polygon_area(BOUNDARY_PX)
    scale = math.sqrt(SITE_AREA_M2 / site_area_px)
    ox, oz = bbox_center(BOUNDARY_PX)

    def to_m(p):
        return ((p[0] - ox) * scale, (p[1] - oz) * scale)

    def to_wgs(p):
        x, z = to_m(p)
        return (
            LON0 + (x - to_m((2369, 3932))[0]) / M_PER_DEG_LON,
            LAT0 - (z - to_m((2369, 3932))[1]) / M_PER_DEG_LAT,
        )

    def px(x_m, z_m):
        return (ox + x_m / scale, oz + z_m / scale)

    # --- features -------------------------------------------------------
    features = []
    for fid, name, kind, category, poly, floors, height, conf, source, business in FEATURES:
        meters = [to_m(p) for p in poly]
        lonlat = [to_wgs(p) for p in poly]
        cx, cz = centroid(meters)
        xs = [p[0] for p in meters]
        zs = [p[1] for p in meters]
        features.append(
            {
                "id": fid,
                "name": name,
                "kind": kind,
                "category": category,
                "business_id": business,
                "floors": floors,
                "height_m": height,
                "confidence": conf,
                "source_id": source,
                "polygon": [[round(x, 2), round(z, 2)] for x, z in meters],
                "lonlat": [[round(lon, 7), round(lat, 7)] for lon, lat in lonlat],
                "center": [round(cx, 2), round(cz, 2)],
                "bbox": {
                    "x": round((min(xs) + max(xs)) / 2, 2),
                    "z": round((min(zs) + max(zs)) / 2, 2),
                    "width": round(max(xs) - min(xs), 2),
                    "depth": round(max(zs) - min(zs), 2),
                },
            }
        )

    # --- validation -----------------------------------------------------
    business = [f for f in features if f["business_id"]]
    lakes = [f for f in features if f["kind"] == "water"]
    nodes = {n[0]: n for n in NAV_NODES}
    edges = []
    seen = set()
    for a, b in NAV_EDGES:
        for start, end in ((a, b), (b, a)):
            if (start, end) in seen:
                continue
            seen.add((start, end))
            ax, az = nodes[start][2], nodes[start][3]
            bx, bz = nodes[end][2], nodes[end][3]
            edges.append((start, end, round(math.hypot(bx - ax, bz - az), 2)))

    problems = []
    for start, end, _ in edges:
        a = (nodes[start][2], nodes[start][3])
        b = (nodes[end][2], nodes[end][3])
        for f in business + lakes:
            if segment_hits_rect(a, b, f["polygon"]):
                problems.append(f"{start}->{end} crosses {f['name']}")

    # connectivity to the south gate
    adjacency = {}
    for start, end, _ in edges:
        adjacency.setdefault(start, set()).add(end)
    reached = {"nav-assembly"}
    queue = ["nav-assembly"]
    while queue:
        for nxt in adjacency.get(queue.pop(), ()):
            if nxt not in reached:
                reached.add(nxt)
                queue.append(nxt)
    unreachable = sorted(set(nodes) - reached)

    track = next(f for f in features if f["id"] == "track")
    track_rx = (max(p[0] for p in track["polygon"]) - min(p[0] for p in track["polygon"])) / 2
    track_rz = (max(p[1] for p in track["polygon"]) - min(p[1] for p in track["polygon"])) / 2
    track_area = math.pi * track_rx * track_rz
    site_area = site_area_px * scale * scale

    if problems:
        raise SystemExit("navigation graph crosses an obstacle:\n  " + "\n  ".join(problems))
    if unreachable:
        raise SystemExit("unreachable navigation nodes: " + ", ".join(unreachable))
    if not 15 <= len(nodes) <= 20:
        raise SystemExit(f"navigation node count {len(nodes)} outside 15-20")

    # --- outputs --------------------------------------------------------
    geo = {
        "type": "FeatureCollection",
        "name": "campus-guandu-replica",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "properties": {
            "disclaimer": DISCLAIMER,
            "scale_m_per_px": round(scale, 6),
            "origin_px": [round(ox, 2), round(oz, 2)],
            "anchor": {"lat": LAT0, "lon": LON0, "feature": "south-gate"},
            "source": "S1",
        },
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[*f["lonlat"], f["lonlat"][0]]]},
                "properties": {
                    "id": f["id"],
                    "name": f["name"],
                    "kind": f["kind"],
                    "category": f["category"],
                    "source_id": f["source_id"],
                    "confidence": f["confidence"],
                    "floors": f["floors"] or None,
                    "height_m": f["height_m"],
                    "business_id": f["business_id"] or None,
                },
            }
            for f in features
        ],
    }
    geo["features"].append(
        {
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[*[to_wgs(p) for p in BOUNDARY_PX], to_wgs(BOUNDARY_PX[0])]],
            },
            "properties": {
                "id": "campus-boundary",
                "name": "官渡校区边界（示意）",
                "kind": "boundary",
                "category": "校园边界",
                "source_id": "S1/S8",
                "confidence": "C",
                "floors": None,
                "height_m": 0,
                "business_id": None,
            },
        }
    )
    geo["features"].append(
        {
            "type": "Feature",
            "geometry": {
                "type": "MultiLineString",
                "coordinates": [[to_wgs(p) for p in road[2]] for road in ROADS_PX],
            },
            "properties": {
                "id": "campus-roads",
                "name": "校园主干道（示意）",
                "kind": "road",
                "category": "道路",
                "source_id": "S1",
                "confidence": "C",
                "floors": None,
                "height_m": 0,
                "business_id": None,
            },
        }
    )
    (DERIVED / "campus.geojson").write_text(
        json.dumps(geo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    with (DERIVED / "buildings.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "id",
                "name",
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
        for f in features:
            if f["kind"] in {"water", "gate"}:
                continue
            writer.writerow(
                [
                    f["id"],
                    f["name"],
                    f["category"],
                    f["business_id"],
                    f["floors"] or "",
                    f["height_m"],
                    f["bbox"]["x"],
                    f["bbox"]["z"],
                    f["bbox"]["width"],
                    f["bbox"]["depth"],
                    0,
                    f["source_id"],
                    f["confidence"],
                ]
            )

    control = []
    for fid in ("south-gate", "east-gate", "west-gate", "bld-library", "track"):
        f = next(item for item in features if item["id"] == fid)
        cxp, cyp = bbox_center(next(item[4] for item in FEATURES if item[0] == fid))
        control.append(
            {
                "id": fid,
                "name": f["name"],
                "pixel": [round(cxp, 2), round(cyp, 2)],
                "meter": f["center"] if fid != "track" else f["center"],
            }
        )

    transform = {
        "disclaimer": DISCLAIMER,
        "source_image": "data/campus/raw/plan/guandu-plan-2020-p2.jpg",
        "pixel_space": [PIXEL_WIDTH, PIXEL_HEIGHT],
        "scale_m_per_px": round(scale, 6),
        "origin_px": [round(ox, 2), round(oz, 2)],
        "rotation_deg": 0.0,
        "axes": {"+X": "东", "+Y": "上", "+Z": "南", "unit": "米"},
        "method": "从2020官方平面图逐点描图；以校区约500亩面积标定比例尺，以北为上（旋转0°）",
        "control_points": control,
        "checks": {
            "site_area_target_m2": round(SITE_AREA_M2, 0),
            "site_area_measured_m2": round(site_area, 0),
            "site_area_residual_pct": round((site_area / SITE_AREA_M2 - 1) * 100, 2),
            "track_area_target_m2": TRACK_AREA_M2,
            "track_area_measured_m2": round(track_area, 0),
            "track_area_residual_pct": round((track_area / TRACK_AREA_M2 - 1) * 100, 2),
        },
        "anchor_wgs84": {"lat": LAT0, "lon": LON0, "feature": "south-gate"},
        "residual_note": "控制点为同一描图源的自洽配准，不构成测绘精度；残差仅为比例校验。",
    }
    (DERIVED / "transform.json").write_text(
        json.dumps(transform, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    layout = {
        "meta": {
            "disclaimer": DISCLAIMER,
            "version": "0.8.0",
            "scale_m_per_px": round(scale, 6),
            "origin_px": [round(ox, 2), round(oz, 2)],
            "anchor": {"lat": LAT0, "lon": LON0},
            "note": "静态视觉层；业务数据仍由 API 提供。建筑外廓为示意，非测绘成果。",
            "layers": {
                "business": [
                    "bld-library",
                    "bld-teaching",
                    "bld-lab",
                    "bld-sports",
                    "bld-canteen",
                    "bld-dorm",
                ],
                "landmark": [
                    "south-gate",
                    "teaching-2",
                    "tech-building",
                    "tech-hall",
                    "office-complex",
                    "east-lake",
                    "west-lake",
                    "track",
                ],
                "background": [],
            },
        },
        "boundary": [[round(x, 2), round(z, 2)] for x, z in (to_m(p) for p in BOUNDARY_PX)],
        "roads": [
            {
                "id": rid,
                "name": name,
                "points": [[round(x, 2), round(z, 2)] for x, z in (to_m(p) for p in pts)],
            }
            for rid, name, pts in ROADS_PX
        ],
        "features": [
            {
                "id": f["id"],
                "name": f["name"],
                "kind": f["kind"],
                "category": f["category"],
                "business_id": f["business_id"],
                "floors": f["floors"],
                "height_m": f["height_m"],
                "confidence": f["confidence"],
                "polygon": f["polygon"],
                "center": f["center"],
            }
            for f in features
        ],
        "labels": [
            {"id": "bld-library", "name": "图书馆", "x": -53.0, "z": 113.0, "y": 26},
            {"id": "bld-teaching", "name": "第一教学楼", "x": 71.0, "z": 203.0, "y": 31},
            {"id": "bld-lab", "name": "学科实验楼", "x": 145.0, "z": 320.0, "y": 31},
            {"id": "bld-sports", "name": "体育馆", "x": 27.0, "z": 45.0, "y": 21},
            {"id": "bld-canteen", "name": "第一食堂", "x": -189.0, "z": 3.0, "y": 20},
            {"id": "bld-dorm", "name": "学生宿舍一区", "x": -81.0, "z": -24.0, "y": 30},
            {"id": "south-gate", "name": "南门", "x": 67.0, "z": 363.0, "y": 12},
            {"id": "teaching-2", "name": "第二教学楼", "x": -65.0, "z": 240.0, "y": 27},
            {"id": "tech-building", "name": "科技楼", "x": 50.0, "z": -40.0, "y": 32},
            {"id": "tech-hall", "name": "科技会堂", "x": 50.0, "z": -95.0, "y": 20},
            {"id": "office-complex", "name": "综合办公楼", "x": 93.0, "z": 50.0, "y": 38},
            {"id": "east-lake", "name": "东湖", "x": 153.0, "z": -30.0, "y": 6},
            {"id": "west-lake", "name": "西湖", "x": -30.0, "z": 331.0, "y": 6},
            {"id": "track", "name": "田径场", "x": -115.0, "z": -155.0, "y": 6},
        ],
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
        "navigation": {
            "nodes": [
                {"id": nid, "name": nname, "x": x, "z": z, "is_exit": is_exit}
                for nid, nname, x, z, is_exit in NAV_NODES
            ],
            "edges": [{"from": a, "to": b, "distance": d} for a, b, d in edges],
        },
    }
    (PUBLIC / "campus-layout.json").write_text(
        json.dumps(layout, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"scale={scale:.6f} m/px origin=({ox:.1f},{oz:.1f})")
    print(f"site_area={site_area:.0f} m2 ({(site_area / SITE_AREA_M2 - 1) * 100:+.2f}%)")
    print(f"track_area={track_area:.0f} m2 ({(track_area / TRACK_AREA_M2 - 1) * 100:+.2f}%)")
    print(
        f"features={len(features)} buildings={sum(1 for f in features if f['kind'] == 'building')}"
    )
    print(f"nav_nodes={len(nodes)} nav_edges={len(edges)}")


if __name__ == "__main__":
    main()
