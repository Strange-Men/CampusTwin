import type { NavigationEdge, NavigationNode } from "../api/client";

export interface BlockedEdgeOption {
  id: string;
  label: string;
  accessible: boolean;
}

export interface BlockedEdgeSelection {
  options: BlockedEdgeOption[];
  peripheralCount: number;
  allCount: number;
  selectedCount: number;
}

export interface BlockedEdgeInput {
  edges: NavigationEdge[];
  nodes: NavigationNode[];
  buildingId: string;
  startNodeId: string;
  exitNodeId: string;
  selectedIds: string[];
  showAll: boolean;
}

/** Entrance nodes for a business building: building_id match or ent-{buildingId}. */
export function entranceNodeIds(
  nodes: NavigationNode[],
  buildingId: string,
): string[] {
  const staticId = `ent-${buildingId}`;
  return nodes
    .filter((node) => node.building_id === buildingId || node.id === staticId)
    .map((node) => node.id);
}

/** Anchor nodes whose directly adjacent accessible edges form the default list. */
export function adjacentNodeIds(
  nodes: NavigationNode[],
  buildingId: string,
  startNodeId: string,
  exitNodeId: string,
): Set<string> {
  return new Set([
    startNodeId,
    exitNodeId,
    ...entranceNodeIds(nodes, buildingId),
  ]);
}

/**
 * Default blocked-edge options are only accessible directed edges touching the event
 * building entrance, the current start, or the current exit. "Show all" expands to every
 * accessible edge. Selected IDs are always merged back into the options so a filter change
 * can never silently drop a blocked edge from the Select.
 */
export function selectBlockedEdges({
  edges,
  nodes,
  buildingId,
  startNodeId,
  exitNodeId,
  selectedIds,
  showAll,
}: BlockedEdgeInput): BlockedEdgeSelection {
  const accessible = edges.filter((edge) => edge.accessible);
  const anchors = adjacentNodeIds(nodes, buildingId, startNodeId, exitNodeId);
  const peripheral = accessible.filter(
    (edge) => anchors.has(edge.from_node_id) || anchors.has(edge.to_node_id),
  );
  const selected = new Set(selectedIds);
  const byId = new Map(edges.map((edge) => [edge.id, edge]));
  const base = showAll ? accessible : peripheral;
  const merged = new Map<string, NavigationEdge>();
  for (const edge of base) merged.set(edge.id, edge);
  for (const id of selected) {
    const edge = byId.get(id);
    if (edge) merged.set(edge.id, edge);
  }
  const names = new Map(nodes.map((node) => [node.id, node.name]));
  const options = [...merged.values()]
    .sort((a, b) => a.id.localeCompare(b.id))
    .map((edge) => ({
      id: edge.id,
      label:
        (names.get(edge.from_node_id) ?? edge.from_node_id) +
        " → " +
        (names.get(edge.to_node_id) ?? edge.to_node_id) +
        (edge.accessible ? "" : "（不可通行）"),
      accessible: edge.accessible,
    }));
  return {
    options,
    peripheralCount: peripheral.length,
    allCount: accessible.length,
    selectedCount: selected.size,
  };
}
