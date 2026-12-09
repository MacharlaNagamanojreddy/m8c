import { Float, Points, PointMaterial } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import { MathUtils, type Group } from "three";

/** A slow field of particles with a few drifting wireframe solids, behind the whole app. */

function randomInSphere(count: number, radius: number): Float32Array {
  const out = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    const u = Math.random();
    const v = Math.random();
    const theta = 2 * Math.PI * u;
    const phi = Math.acos(2 * v - 1);
    const r = radius * Math.cbrt(Math.random());
    out[i * 3] = r * Math.sin(phi) * Math.cos(theta);
    out[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta);
    out[i * 3 + 2] = r * Math.cos(phi);
  }
  return out;
}

const SOLIDS = [
  { pos: [-7, 3.2, -4] as const, kind: "ico", size: 1.5, color: "#7aa2ff" },
  { pos: [7.5, -2.4, -5] as const, kind: "octa", size: 1.7, color: "#c084fc" },
  { pos: [5.5, 4.2, -7] as const, kind: "torus", size: 1.2, color: "#22d3ee" },
  { pos: [-6, -4, -6] as const, kind: "ico", size: 1.1, color: "#f472b6" },
];

function Field({ dark }: { dark: boolean }) {
  const group = useRef<Group>(null);
  const positions = useMemo(() => randomInSphere(1400, 14), []);

  useFrame((state, dt) => {
    const g = group.current;
    if (!g) return;
    g.rotation.y += dt * 0.018;
    g.rotation.x = MathUtils.damp(g.rotation.x, state.pointer.y * 0.12, 2, dt);
    g.position.x = MathUtils.damp(g.position.x, -state.pointer.x * 0.6, 2, dt);
    g.position.y = MathUtils.damp(g.position.y, -state.pointer.y * 0.4, 2, dt);
  });

  return (
    <group ref={group}>
      <Points positions={positions} stride={3} frustumCulled={false}>
        <PointMaterial
          transparent
          size={0.05}
          sizeAttenuation
          depthWrite={false}
          color={dark ? "#a9bcff" : "#5b6fd6"}
          opacity={dark ? 0.75 : 0.5}
        />
      </Points>
      {SOLIDS.map((s) => (
        <Float key={s.color} speed={0.8} rotationIntensity={1.2} floatIntensity={1.5} position={[...s.pos]}>
          <mesh>
            {s.kind === "ico" && <icosahedronGeometry args={[s.size, 0]} />}
            {s.kind === "octa" && <octahedronGeometry args={[s.size, 0]} />}
            {s.kind === "torus" && <torusGeometry args={[s.size, 0.3, 12, 36]} />}
            <meshBasicMaterial color={s.color} wireframe transparent opacity={dark ? 0.35 : 0.28} />
          </mesh>
        </Float>
      ))}
    </group>
  );
}

export default function BackgroundScene({ dark }: { dark: boolean }) {
  return (
    <Canvas
      dpr={[1, 1.5]}
      camera={{ position: [0, 0, 9], fov: 55 }}
      gl={{ alpha: true, antialias: false, powerPreference: "low-power" }}
      eventSource={typeof document !== "undefined" ? document.body : undefined}
      eventPrefix="client"
    >
      <Field dark={dark} />
    </Canvas>
  );
}
