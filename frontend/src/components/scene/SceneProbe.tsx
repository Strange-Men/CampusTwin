import { useEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import type { NavigationGraph } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";

interface SceneCounts {
  buildings: string;
  lod2: string;
  lod15: string;
  entrances: string;
  labels: string;
}

/**
 * Exposes scene inventory and the renderer's last-frame stats for screenshots and tests.
 * Static inventory and the WebGL renderer string are resolved once per layout/graph and
 * context; only the cheap per-frame draw-call counters run every frame.
 */
export function SceneProbe({
  layout,
  graph,
}: {
  layout: CampusLayout | null;
  graph: NavigationGraph;
}) {
  const { gl } = useThree();
  const counts = useMemo<SceneCounts>(() => {
    const buildings =
      layout?.features.filter((feature) => feature.kind === "building") ?? [];
    return {
      buildings: String(buildings.length),
      lod2: String(
        buildings.filter((feature) => (feature.lod ?? 0) >= 2).length,
      ),
      lod15: String(
        buildings.filter((feature) => feature.tier === "background").length,
      ),
      entrances: String(
        graph.nodes.filter(
          (node) => node.building_id !== null || node.id.startsWith("ent-"),
        ).length,
      ),
      labels: String(layout?.labels.length ?? 0),
    };
  }, [layout, graph]);
  const renderer = useMemo(() => {
    const context = gl.getContext();
    const debug = context.getExtension("WEBGL_debug_renderer_info") as {
      UNMASKED_RENDERER_WEBGL: number;
    } | null;
    return String(
      debug
        ? context.getParameter(debug.UNMASKED_RENDERER_WEBGL)
        : context.getParameter(context.RENDERER),
    );
  }, [gl]);
  useEffect(() => {
    const element = gl.domElement;
    element.setAttribute("data-building-count", counts.buildings);
    element.setAttribute("data-lod2-count", counts.lod2);
    element.setAttribute("data-lod15-count", counts.lod15);
    element.setAttribute("data-entrance-count", counts.entrances);
    element.setAttribute("data-scene-label-count", counts.labels);
    element.setAttribute("data-renderer", renderer);
  }, [gl, counts, renderer]);
  const lastStats = useRef("");
  useFrame(() => {
    const stats = `${gl.info.render.calls}/${gl.info.render.triangles}`;
    if (stats === lastStats.current) return;
    lastStats.current = stats;
    gl.domElement.setAttribute("data-render-stats", stats);
  });
  return null;
}
