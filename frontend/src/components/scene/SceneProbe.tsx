import { useFrame, useThree } from "@react-three/fiber";
import type { NavigationGraph } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";

/** Exposes scene inventory and the renderer's last-frame stats for screenshots and tests. */
export function SceneProbe({
  layout,
  graph,
}: {
  layout: CampusLayout | null;
  graph: NavigationGraph;
}) {
  const { gl } = useThree();
  useFrame(() => {
    const element = gl.domElement;
    const buildings =
      layout?.features.filter((feature) => feature.kind === "building") ?? [];
    element.setAttribute("data-building-count", String(buildings.length));
    element.setAttribute(
      "data-lod2-count",
      String(buildings.filter((feature) => (feature.lod ?? 0) >= 2).length),
    );
    element.setAttribute(
      "data-lod15-count",
      String(
        buildings.filter((feature) => feature.tier === "background").length,
      ),
    );
    element.setAttribute(
      "data-entrance-count",
      String(
        graph.nodes.filter(
          (node) => node.building_id !== null || node.id.startsWith("ent-"),
        ).length,
      ),
    );
    element.setAttribute(
      "data-scene-label-count",
      String(layout?.labels.length ?? 0),
    );
    element.setAttribute(
      "data-render-stats",
      `${gl.info.render.calls}/${gl.info.render.triangles}`,
    );
    const context = gl.getContext();
    const debug = context.getExtension("WEBGL_debug_renderer_info") as {
      UNMASKED_RENDERER_WEBGL: number;
    } | null;
    element.setAttribute(
      "data-renderer",
      String(
        debug
          ? context.getParameter(debug.UNMASKED_RENDERER_WEBGL)
          : context.getParameter(context.RENDERER),
      ),
    );
  });
  return null;
}
