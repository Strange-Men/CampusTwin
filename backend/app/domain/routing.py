import heapq
import math
from collections import defaultdict

from app.domain.contracts import NavigationGraph, RiskCircle, RoutePoint, RouteResult
from app.domain.errors import DomainError

ASSUMPTIONS = [
    "仅使用室外示意导航图与正边权，不含楼内消防设施或实时人群流量",
    "风险圈为人工设置的规则区域，不模拟烟气、温度或建筑结构物理变化",
    "路线长度为示意坐标距离，动画不代表真实人员疏散时间",
    "本结果不得用作实际消防疏散指引",
]


def segment_hits_circle(ax: float, az: float, bx: float, bz: float, circle: RiskCircle) -> bool:
    dx, dz = bx - ax, bz - az
    length_squared = dx * dx + dz * dz
    t = (
        max(0.0, min(1.0, ((circle.x - ax) * dx + (circle.z - az) * dz) / length_squared))
        if length_squared
        else 0.0
    )
    return math.hypot(ax + t * dx - circle.x, az + t * dz - circle.z) <= circle.radius + 1e-9


def plan_route(
    graph: NavigationGraph,
    start: str,
    goal: str,
    hazards: list[RiskCircle],
    blocked: list[str],
    *,
    require_exit: bool = True,
) -> RouteResult:
    nodes = {n.id: n for n in graph.nodes}
    edges = {e.id: e for e in graph.edges}
    if start not in nodes or goal not in nodes:
        raise DomainError("NAV_NODE_NOT_FOUND", "导航起点或目标不存在", 404)
    if require_exit and not nodes[goal].is_exit:
        raise DomainError("INVALID_EXIT", "目标必须是导航图集合点", 422)
    if any(edge_id not in edges for edge_id in blocked):
        raise DomainError("NAV_EDGE_NOT_FOUND", "临时阻断边不属于当前导航图", 422)
    blocked_nodes = {
        n.id
        for n in graph.nodes
        if any(math.hypot(n.x - c.x, n.z - c.z) <= c.radius + 1e-9 for c in hazards)
    }
    blocked_edges = set(blocked)
    neighbors: dict[str, list[tuple[str, float, str]]] = defaultdict(list)
    heuristic_scale = 1.0
    for edge in graph.edges:
        if edge.from_node_id not in nodes or edge.to_node_id not in nodes:
            raise DomainError("NAV_GRAPH_INVALID", "导航边引用缺失节点", 503)
        a, b = nodes[edge.from_node_id], nodes[edge.to_node_id]
        if a.campus_id != b.campus_id:
            raise DomainError("NAV_GRAPH_INVALID", "导航边不能跨越校园", 503)
        geometric = math.hypot(a.x - b.x, a.z - b.z)
        if geometric:
            heuristic_scale = min(heuristic_scale, edge.distance / geometric)
        if (
            not edge.accessible
            or a.id in blocked_nodes
            or b.id in blocked_nodes
            or any(segment_hits_circle(a.x, a.z, b.x, b.z, c) for c in hazards)
        ):
            blocked_edges.add(edge.id)
        if edge.id not in blocked_edges:
            neighbors[a.id].append((b.id, edge.distance, edge.id))
    for adjacent in neighbors.values():
        adjacent.sort(key=lambda edge: (edge[0], edge[2]))

    def result(path: list[str], distance: float | None, reason: str, visited: int) -> RouteResult:
        messages = {
            "route_found": "已在可通行导航图中找到绕开风险区域的路径",
            "already_at_exit": "起点已位于选定集合点，无需规划移动路线",
            "start_blocked": "起点位于风险区域，不能从危险位置生成安全路径",
            "exit_blocked": "目标集合点位于风险区域，请选择其他集合点",
            "no_path": "当前风险与通道阻断条件下不可达，不存在可用路径",
        }
        recommendations = [
            "复核模拟事件建筑、风险半径及导航起点，确保演示参数与场景一致",
            "将风险区域与被阻断通道标记为不可通行，保留事件及推演记录",
            "仅在教学演示中播放此路线；实际事件应依照经核准的现场预案",
        ]
        if not path:
            recommendations.insert(
                0, "本次不可达；可选择安全起点/其他集合点，或调整模拟阻断条件后重新推演"
            )
        return RouteResult.model_validate(
            dict(
                start_node_id=start,
                exit_node_id=goal,
                requested_blocked_edge_ids=sorted(set(blocked)),
                outcome="reachable" if path else "unreachable",
                reason=reason,
                message=messages[reason],
                distance_m=distance,
                node_ids=path,
                points=[
                    RoutePoint(node_id=node_id, x=nodes[node_id].x, z=nodes[node_id].z)
                    for node_id in path
                ],
                blocked_node_ids=sorted(blocked_nodes),
                blocked_edge_ids=sorted(blocked_edges),
                visited_nodes=visited,
                hazards=hazards,
                recommendations=recommendations,
                assumptions=ASSUMPTIONS,
                graph_version=graph.version,
            )
        )

    if start in blocked_nodes:
        return result([], None, "start_blocked", 0)
    if goal in blocked_nodes:
        return result([], None, "exit_blocked", 0)
    if start == goal:
        return result([start], 0.0, "already_at_exit", 1)

    def heuristic(node_id: str) -> float:
        n, target = nodes[node_id], nodes[goal]
        return heuristic_scale * math.hypot(n.x - target.x, n.z - target.z)

    queue: list[tuple[float, float, str]] = [(heuristic(start), 0.0, start)]
    costs = {start: 0.0}
    parents: dict[str, str] = {}
    visited = 0
    while queue:
        _, cost, node_id = heapq.heappop(queue)
        if cost != costs.get(node_id):
            continue
        visited += 1
        if node_id == goal:
            path = [goal]
            while path[-1] != start:
                path.append(parents[path[-1]])
            path.reverse()
            return result(path, cost, "route_found", visited)
        for target, weight, _ in neighbors[node_id]:
            candidate = cost + weight
            if candidate < costs.get(target, math.inf):
                costs[target] = candidate
                parents[target] = node_id
                heapq.heappush(queue, (candidate + heuristic(target), candidate, target))
    return result([], None, "no_path", visited)
