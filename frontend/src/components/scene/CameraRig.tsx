import { useEffect, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import { Vector3 } from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { Building, NavigationGraph } from "../../api/client";
import type { CampusLayout, CameraPreset } from "../../campus/layout";
import { useCampus } from "../../state/campus";

interface Motion {
  from: Vector3;
  to: Vector3;
  fromTarget: Vector3;
  toTarget: Vector3;
  startedAt: number;
  advanced?: boolean;
}
export function CameraRig({
  buildings,
  graph,
  layout,
  presets,
  selected,
  focusVersion,
}: {
  buildings: Building[];
  graph: NavigationGraph;
  layout?: CampusLayout | null;
  presets: CameraPreset[];
  selected?: Building;
  focusVersion: number;
}) {
  const { camera, gl, size, invalidate } = useThree();
  const view = useCampus((s) => s.view),
    tourStatus = useCampus((s) => s.tour.status);
  const pauseTour = useCampus((s) => s.pauseTour),
    nextTour = useCampus((s) => s.nextTour);
  const controls = useRef<OrbitControls | null>(null),
    motion = useRef<Motion | null>(null),
    hold = useRef<number | null>(null),
    frameCount = useRef(0);
  const lastCommand = useRef(-1),
    lastAspect = useRef(0);
  const aspect = size.width / Math.max(size.height, 1);
  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.enableDamping = true;
    orbit.dampingFactor = 0.12;
    orbit.minDistance = 24;
    orbit.maxDistance = 500;
    orbit.maxPolarAngle = Math.PI / 2.08;
    const interrupt = () => {
      motion.current = null;
      hold.current = null;
      pauseTour();
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") interrupt();
    };
    const requestFrame = () => invalidate();
    orbit.addEventListener("change", requestFrame);
    orbit.addEventListener("start", interrupt);
    orbit.listenToKeyEvents(gl.domElement);
    gl.domElement.setAttribute("tabindex", "0");
    gl.domElement.setAttribute(
      "aria-label",
      "校园三维视图，可使用鼠标或方向键操作",
    );
    gl.domElement.addEventListener("keydown", key);
    controls.current = orbit;
    invalidate();
    return () => {
      orbit.removeEventListener("change", requestFrame);
      orbit.removeEventListener("start", interrupt);
      gl.domElement.removeEventListener("keydown", key);
      orbit.dispose();
      controls.current = null;
    };
  }, [camera, gl, invalidate, pauseTour]);
  useEffect(() => {
    if (
      !controls.current ||
      (lastCommand.current === focusVersion &&
        Math.abs(lastAspect.current - aspect) < 0.01)
    )
      return;
    const initial = lastCommand.current < 0;
    lastCommand.current = focusVersion;
    lastAspect.current = aspect;
    hold.current = null;
    const xs = graph.nodes.map((n) => n.x),
      zs = graph.nodes.map((n) => n.z);
    buildings.forEach((b) => {
      xs.push(b.x - b.width / 2, b.x + b.width / 2);
      zs.push(b.z - b.depth / 2, b.z + b.depth / 2);
    });
    const minX = Math.min(...xs),
      maxX = Math.max(...xs),
      minZ = Math.min(...zs),
      maxZ = Math.max(...zs);
    const target = new Vector3((minX + maxX) / 2, 0, (minZ + maxZ) / 2);
    const span = Math.max(maxX - minX, maxZ - minZ) + 40;
    const distance =
      ((span / (2 * Math.tan((42 * Math.PI) / 360))) * 1.2) /
      Math.min(1, aspect);
    let position = target
      .clone()
      .add(new Vector3(0.78, 1, 1.05).normalize().multiplyScalar(distance));
    if (view === "top")
      position = target.clone().add(new Vector3(0, distance * 0.85, 0.05));
    if (view === "east")
      position = target
        .clone()
        .add(new Vector3(1, 0.68, 0.1).normalize().multiplyScalar(distance));
    const preset = presets.find((item) => item.id === view);
    if (preset) {
      target.set(...preset.target);
      position.set(...preset.position);
    }
    if (view === "entrance" && selected) {
      const feature = layout?.features.find(
        (item) => item.business_id === selected.id || item.id === selected.id,
      );
      const entrance = feature?.entrance;
      const node = entrance
        ? graph.nodes.find((item) => item.id === entrance.node_id)
        : undefined;
      const ex = node?.x ?? entrance?.x ?? selected.x;
      const ez = node?.z ?? entrance?.z ?? selected.z;
      const cx = feature?.center[0] ?? selected.x;
      const cz = feature?.center[1] ?? selected.z;
      const dx = ex - cx;
      const dz = ez - cz;
      const length = Math.hypot(dx, dz) || 1;
      const nx = dx / length;
      const nz = dz / length;
      target.set(ex, 4, ez);
      position.set(ex + nx * 34 - nz * 12, 18, ez + nz * 34 + nx * 12);
    }
    if ((view === "focus" || view === "tour") && selected) {
      target.set(selected.x, selected.height * 0.36, selected.z);
      const reach =
        (Math.max(selected.width, selected.depth, selected.height) *
          (view === "tour" ? 2.35 : 1.95)) /
        Math.min(1, aspect);
      position.set(
        selected.x + reach * 0.7,
        selected.height + reach * 0.8,
        selected.z + reach,
      );
    }
    if (initial || tourStatus === "paused") {
      camera.position.copy(position);
      controls.current.target.copy(target);
      controls.current.update();
      motion.current = null;
      hold.current = null;
    } else
      motion.current = {
        from: camera.position.clone(),
        to: position,
        fromTarget: controls.current.target.clone(),
        toTarget: target,
        startedAt: performance.now(),
      };
    invalidate();
  }, [
    focusVersion,
    view,
    selected,
    buildings,
    graph,
    layout,
    presets,
    aspect,
    camera,
    invalidate,
    tourStatus,
  ]);
  // Pausing freezes the camera where it is: drop the in-flight transition instead of
  // leaving a motion that can never advance, and repaint so the probe reports idle.
  useEffect(() => {
    if (tourStatus !== "paused" || !motion.current) return;
    motion.current = null;
    hold.current = null;
    invalidate();
  }, [tourStatus, invalidate]);
  useFrame(() => {
    const now = performance.now();
    const orbit = controls.current;
    if (!orbit) return;
    const moving = tourStatus === "paused" ? null : motion.current;
    if (moving) {
      let t = Math.min(1, Math.max(0, (now - moving.startedAt) / 1700));
      // Render at least one intermediate frame even when the first frame arrives late,
      // so a slow software rasterizer never teleports between stations.
      if (!moving.advanced) {
        moving.advanced = true;
        t = Math.min(t, 0.98);
      }
      const ease = t * t * (3 - 2 * t);
      camera.position.lerpVectors(moving.from, moving.to, ease);
      orbit.target.lerpVectors(moving.fromTarget, moving.toTarget, ease);
      if (t === 1) motion.current = null;
      invalidate();
    }
    orbit.update();
    if (view === "tour" && tourStatus === "running" && !motion.current) {
      hold.current ??= now;
      invalidate();
      if (now - hold.current >= 3500) {
        hold.current = null;
        nextTour();
      }
    }
    gl.domElement.setAttribute(
      "data-camera-state",
      motion.current ? "moving" : "idle",
    );
    gl.domElement.setAttribute(
      "data-camera-position",
      camera.position
        .toArray()
        .map((n) => n.toFixed(2))
        .join(","),
    );
    gl.domElement.setAttribute("data-camera-view", view);
    gl.domElement.setAttribute(
      "data-frame-count",
      String(++frameCount.current),
    );
  });
  return null;
}
