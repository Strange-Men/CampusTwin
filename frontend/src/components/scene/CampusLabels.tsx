import { useEffect, useMemo } from "react";
import { CanvasTexture } from "three";
import type { Building } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";
import { statusColors } from "../../design";

export function labelTexture(name: string, color: string, width = 512) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = 128;
  const context = canvas.getContext("2d")!;
  context.fillStyle = "#0b1b2deb";
  context.beginPath();
  context.roundRect(3, 3, width - 6, 122, 18);
  context.fill();
  context.strokeStyle = color;
  context.lineWidth = 3;
  context.stroke();
  context.fillStyle = "#e4f5fc";
  context.font = `500 ${width > 512 ? 58 : 60}px "Microsoft YaHei", sans-serif`;
  context.textAlign = "center";
  context.fillText(name, width / 2, 84);
  return new CanvasTexture(canvas);
}

export function Label({
  name,
  position,
  color,
  scale,
  onClick,
}: {
  name: string;
  position: [number, number, number];
  color: string;
  scale: number;
  onClick?: () => void;
}) {
  const texture = useMemo(
    () => labelTexture(name, color, name.length > 6 ? 640 : 512),
    [name, color],
  );
  useEffect(() => () => texture.dispose(), [texture]);
  return (
    <sprite
      position={position}
      scale={[0.11 * scale, 0.0275 * scale, 1]}
      onClick={
        onClick
          ? (event) => {
              event.stopPropagation();
              onClick();
            }
          : undefined
      }
    >
      <spriteMaterial
        map={texture}
        transparent
        depthTest={false}
        sizeAttenuation={false}
      />
    </sprite>
  );
}

/**
 * Labels: six business buildings (from the API), eight building landmarks and four scene
 * landmarks (from the layout). Business labels come from the API; the remaining twelve
 * labels are layout-only, so no name appears twice.
 */
export function CampusLabels({
  layout,
  buildings,
  selectedId,
  onSelect,
}: {
  layout: CampusLayout;
  buildings: Building[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const features = useMemo(
    () => new Map(layout.features.map((feature) => [feature.id, feature])),
    [layout],
  );
  const businessIds = useMemo(
    () => new Set(layout.meta.layers.business),
    [layout],
  );
  const extraLabels = useMemo(
    () => layout.labels.filter((label) => !businessIds.has(label.id)),
    [layout, businessIds],
  );
  return (
    <group name="campus-labels">
      {buildings.map((building) => {
        const feature = features.get(building.id);
        const color =
          building.status === "normal"
            ? building.id === selectedId
              ? "#77def4"
              : "#719db7"
            : statusColors[building.status];
        return (
          <Label
            key={building.id}
            name={building.name}
            position={[
              feature?.center[0] ?? building.x,
              (feature?.height_m ?? building.height) + 6,
              feature?.center[1] ?? building.z,
            ]}
            color={color}
            scale={building.id === selectedId ? 1.15 : 0.9}
            onClick={() => onSelect(building.id)}
          />
        );
      })}
      {extraLabels.map((label) => (
        <Label
          key={label.id}
          name={label.name}
          position={[label.x, label.y, label.z]}
          color={label.tier === "scene" ? "#9bbfc2" : "#8fb6c4"}
          scale={label.tier === "scene" ? 0.68 : 0.78}
        />
      ))}
    </group>
  );
}
