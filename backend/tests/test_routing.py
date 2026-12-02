import math
import random

import pytest
from app.domain.contracts import NavigationEdgeView, NavigationGraph, NavigationNodeView, RiskCircle
from app.domain.errors import DomainError
from app.domain.routing import plan_route, segment_hits_circle


def graph(
    points: list[tuple[float, float]], edges: list[tuple[int, int, float]]
) -> NavigationGraph:
    return NavigationGraph(
        nodes=[
            NavigationNodeView(
                id=str(i),
                campus_id="test",
                building_id=None,
                name=str(i),
                x=x,
                z=z,
                is_exit=i == len(points) - 1,
            )
            for i, (x, z) in enumerate(points)
        ],
        edges=[
            NavigationEdgeView(
                id=str(i), from_node_id=str(a), to_node_id=str(b), distance=w, accessible=True
            )
            for i, (a, b, w) in enumerate(edges)
        ],
    )


def dijkstra(g: NavigationGraph, start: str, goal: str, excluded: set[str]) -> float:
    # Independent O(V²) oracle, without A* heuristic or heap implementation.
    costs = {n.id: math.inf for n in g.nodes}
    costs[start] = 0
    remaining = set(costs)
    while remaining:
        current = min(remaining, key=lambda n: (costs[n], n))
        remaining.remove(current)
        if current == goal or math.isinf(costs[current]):
            break
        for edge in g.edges:
            if edge.accessible and edge.id not in excluded and edge.from_node_id == current:
                costs[edge.to_node_id] = min(costs[edge.to_node_id], costs[current] + edge.distance)
    return costs[goal]


def test_astar_matches_independent_dijkstra_for_weighted_directed_graphs() -> None:
    rng = random.Random(25)
    for _ in range(80):
        g = graph(
            [(rng.uniform(-30, 30), rng.uniform(-30, 30)) for _ in range(12)],
            [
                (a, b, rng.uniform(0.01, 100))
                for a in range(12)
                for b in range(12)
                if a != b and rng.random() < 0.24
            ],
        )
        excluded = {e.id for e in g.edges if rng.random() < 0.12}
        route = plan_route(g, "0", "11", [], sorted(excluded))
        expected = dijkstra(g, "0", "11", excluded)
        if math.isinf(expected):
            assert route.outcome == "unreachable" and route.points == []
            assert route.distance_m is None
        else:
            assert route.distance_m == pytest.approx(expected)
            assert route.node_ids[0] == "0" and route.node_ids[-1] == "11"
        assert route == plan_route(g, "0", "11", [], sorted(excluded))


def test_risk_tangency_and_edge_intersection_block_without_relaxing() -> None:
    c = RiskCircle(event_id="evt", building_id="bld", x=0, z=0, radius=1)
    assert segment_hits_circle(-2, 1, 2, 1, c)
    assert segment_hits_circle(-2, 0, 2, 0, c)
    assert not segment_hits_circle(-2, 1.01, 2, 1.01, c)
    g = graph([(-2, 1), (2, 1), (0, 3)], [(0, 1, 1), (1, 2, 1), (0, 2, 5)])
    route = plan_route(g, "0", "2", [c], [])
    assert route.node_ids == ["0", "2"] and route.distance_m == 5
    assert "0" in route.blocked_edge_ids
    g.edges[2].accessible = False
    assert plan_route(g, "0", "2", [c], []).reason == "no_path"
    assert plan_route(g, "2", "2", [], []).distance_m == 0
    c.x, c.z = 0, 3
    assert plan_route(g, "2", "2", [c], []).reason == "start_blocked"
    assert plan_route(g, "0", "2", [c], []).reason == "exit_blocked"


@pytest.mark.parametrize(
    "start,goal,blocked,status",
    [("missing", "2", [], 404), ("0", "1", [], 422), ("0", "2", ["missing"], 422)],
)
def test_invalid_route_parameters_rejected(
    start: str, goal: str, blocked: list[str], status: int
) -> None:
    with pytest.raises(DomainError) as error:
        plan_route(graph([(0, 0), (1, 1), (2, 2)], [(0, 2, 2)]), start, goal, [], blocked)
    assert error.value.status == status
