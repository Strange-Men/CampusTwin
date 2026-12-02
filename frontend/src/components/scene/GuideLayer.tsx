import { Quaternion, Vector3 } from "three";
import type { GuidePlan } from "../../api/client";

export function GuideLayer({
  plan,
  selectedId,
}: {
  plan: GuidePlan;
  selectedId: string | null;
}) {
  return (
    <group name="campus-guide-route">
      {plan.legs.map((leg, legIndex) =>
        leg.points.slice(1).map((b, i) => {
          const a = leg.points[i],
            dx = b.x - a.x,
            dz = b.z - a.z,
            length = Math.hypot(dx, dz);
          const active =
            plan.stops.find((s) => s.building.id === selectedId)?.node_id ===
            leg.target_node_id;
          return (
            <mesh
              key={legIndex + "-" + a.node_id + "-" + b.node_id}
              position={[(a.x + b.x) / 2, 0.5, (a.z + b.z) / 2]}
              quaternion={new Quaternion().setFromUnitVectors(
                new Vector3(0, 1, 0),
                new Vector3(dx, 0, dz).normalize(),
              )}
            >
              <cylinderGeometry
                args={[active ? 0.25 : 0.13, active ? 0.25 : 0.13, length, 6]}
              />
              <meshBasicMaterial
                color={active ? "#f9cc80" : "#4ba5ba"}
                transparent
                opacity={active ? 1 : 0.65}
              />
            </mesh>
          );
        }),
      )}
    </group>
  );
}
