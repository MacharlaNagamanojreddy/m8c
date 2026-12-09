import { Edges, Environment, Float, Lightformer, Sparkles } from "@react-three/drei";
import { Canvas, useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import { DoubleSide, MathUtils, type Group } from "three";

/**
 * The "agent core": a faceted crystal around a glowing nucleus, ringed by orbits
 * of small satellites (the tools). It leans toward the pointer. Everything is procedural: no
 * textures, models or network fetches.
 */

const SATELLITES = [
  { radius: 2.15, speed: 0.55, tilt: 0.5, phase: 0, color: "#5eead4", shape: "sphere" },
  { radius: 2.15, speed: 0.55, tilt: 0.5, phase: Math.PI, color: "#f0abfc", shape: "box" },
  { radius: 2.7, speed: -0.38, tilt: -0.7, phase: 1.2, color: "#93c5fd", shape: "octa" },
  { radius: 2.7, speed: -0.38, tilt: -0.7, phase: 4.2, color: "#fde68a", shape: "sphere" },
  { radius: 3.25, speed: 0.26, tilt: 1.05, phase: 2.4, color: "#a5b4fc", shape: "box" },
  { radius: 3.25, speed: 0.26, tilt: 1.05, phase: 5.4, color: "#fda4af", shape: "octa" },
] as const;

function Satellite({ radius, speed, tilt, phase, color, shape }: (typeof SATELLITES)[number]) {
  const orbit = useRef<Group>(null);
  useFrame((_, dt) => {
    if (orbit.current) orbit.current.rotation.y += dt * speed;
  });
  return (
    <group rotation={[tilt, 0, tilt * 0.4]}>
      <group ref={orbit} rotation={[0, phase, 0]}>
        <mesh position={[radius, 0, 0]}>
          {shape === "sphere" && <sphereGeometry args={[0.13, 24, 24]} />}
          {shape === "box" && <boxGeometry args={[0.2, 0.2, 0.2]} />}
          {shape === "octa" && <octahedronGeometry args={[0.17]} />}
          <meshStandardMaterial color={color} emissive={color} emissiveIntensity={1.6} roughness={0.25} />
        </mesh>
      </group>
    </group>
  );
}

function Ring({ radius, tilt, speed, color }: { radius: number; tilt: [number, number, number]; speed: number; color: string }) {
  const ref = useRef<Group>(null);
  useFrame((_, dt) => {
    if (ref.current) ref.current.rotation.z += dt * speed;
  });
  return (
    <group rotation={tilt}>
      <group ref={ref}>
        <mesh>
          <torusGeometry args={[radius, 0.012, 12, 160]} />
          <meshBasicMaterial color={color} transparent opacity={0.55} />
        </mesh>
      </group>
    </group>
  );
}

function Core() {
  const group = useRef<Group>(null);
  const nucleus = useRef<Group>(null);

  useFrame((state, dt) => {
    const g = group.current;
    if (!g) return;
    g.rotation.y = MathUtils.damp(g.rotation.y, state.pointer.x * 0.6, 3.5, dt);
    g.rotation.x = MathUtils.damp(g.rotation.x, -state.pointer.y * 0.35, 3.5, dt);
    if (nucleus.current) {
      const pulse = 1 + Math.sin(state.clock.elapsedTime * 1.8) * 0.06;
      nucleus.current.scale.setScalar(pulse);
    }
  });

  const rings = useMemo(
    () => [
      { radius: 2.15, tilt: [0.5, 0, 0.2] as [number, number, number], speed: 0.12, color: "#7dd3fc" },
      { radius: 2.7, tilt: [-0.7, 0, -0.28] as [number, number, number], speed: -0.09, color: "#c4b5fd" },
      { radius: 3.25, tilt: [1.05, 0, 0.42] as [number, number, number], speed: 0.07, color: "#f9a8d4" },
    ],
    [],
  );

  return (
    <group ref={group}>
      <Float speed={1.5} rotationIntensity={0.35} floatIntensity={0.9}>
        <mesh>
          <icosahedronGeometry args={[1.3, 1]} />
          <meshPhysicalMaterial
            color="#6f8cff"
            emissive="#2c32b8"
            emissiveIntensity={0.5}
            metalness={0.3}
            roughness={0.1}
            clearcoat={1}
            clearcoatRoughness={0.04}
            envMapIntensity={3}
            flatShading
            transparent
            opacity={0.55}
            side={DoubleSide}
          />
          <Edges threshold={12} color="#d6e4ff" />
        </mesh>
        <group ref={nucleus}>
          <mesh>
            <sphereGeometry args={[0.52, 48, 48]} />
            <meshStandardMaterial color="#ffffff" emissive="#7c6bff" emissiveIntensity={2.6} roughness={0.2} />
          </mesh>
          <pointLight color="#8b7bff" intensity={14} distance={9} />
        </group>
      </Float>

      {rings.map((r) => (
        <Ring key={r.radius} {...r} />
      ))}
      {SATELLITES.map((s) => (
        <Satellite key={`${s.radius}-${s.phase}`} {...s} />
      ))}
      <Sparkles count={70} scale={[8, 6, 6]} size={3.2} speed={0.35} color="#b4c4ff" opacity={0.8} />
    </group>
  );
}

export default function AgentCoreScene() {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0, 13.5], fov: 36 }}
      gl={{ alpha: true, antialias: true, powerPreference: "high-performance" }}
      // Listen on the page so the core follows the pointer even when something overlays the canvas.
      eventSource={typeof document !== "undefined" ? document.body : undefined}
      eventPrefix="client"
    >
      <ambientLight intensity={0.35} />
      <directionalLight position={[4, 5, 6]} intensity={1.1} color="#dbe6ff" />
      <Environment resolution={256} background={false}>
        <Lightformer form="rect" intensity={11} position={[-5, 3, 4]} scale={[7, 3, 1]} color="#7aa7ff" />
        <Lightformer form="rect" intensity={9} position={[5, -2, 3]} scale={[6, 3, 1]} color="#c084fc" />
        <Lightformer form="rect" intensity={8} position={[0, 5, 2]} scale={[8, 2, 1]} color="#ffffff" />
        <Lightformer form="ring" intensity={7} position={[0, 4, -4]} scale={5} color="#22d3ee" />
        <Lightformer form="circle" intensity={5} position={[0, -4, 2]} scale={4} color="#ffffff" />
      </Environment>
      <Core />
    </Canvas>
  );
}
