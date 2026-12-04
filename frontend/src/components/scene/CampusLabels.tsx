import { useEffect, useMemo } from "react";
import { CanvasTexture } from "three";
import type { Building } from "../../api/client";
import type { CampusLayout } from "../../campus/layout";
import { statusColors } from "../../design";

function labelTexture(name: string, color: string, width = 512) {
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

function Label({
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
 * Labels for the six business buildings plus the eight landmarks. Labels are sprites with
 * textures created once per name; nothing is rebuilt per frame.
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
  const landmarks = useMemo(() => {
    const ids = new Set(layout.meta.layers.landmark);
    return layout.labels.filter((label) => ids.has(label.id));
  }, [layout]);
  return (
    <group name="campus-labels">
      {buildings.map((building) => {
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
            position={[building.x, building.height + 6, building.z]}
            color={color}
            scale={building.id === selectedId ? 1.32 : 1}
            onClick={() => onSelect(building.id)}
          />
        );
      })}
      {landmarks.map((label) => (
        <Label
          key={label.id}
          name={label.name}
          position={[label.x, label.y, label.z]}
          color="#8fb6c4"
          scale={0.9}
        />
      ))}
    </group>
  );
}
