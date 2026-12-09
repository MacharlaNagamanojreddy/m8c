import { useEffect, useRef } from "react";
import * as THREE from "three";

const RADIUS = 0.2;
const RADIAL_SEGMENTS = 56;
const END = 3.6; // seconds until the glyphs have settled

class FigureEight extends THREE.Curve<THREE.Vector3> {
  constructor() {
    super();
  }

  getPoint(t: number, target = new THREE.Vector3()): THREE.Vector3 {
    const u = t * Math.PI * 2;
    return target.set(1.7 * Math.sin(u) * Math.cos(u), 1.3 * Math.cos(u), 0.42 * Math.sin(u));
  }
}

/** Corner-softened polyline: each inner corner becomes a small quadratic curve. */
function roundPath(points: THREE.Vector3[], radius: number): THREE.Vector3[] {
  const out = [points[0].clone()];
  for (let i = 1; i < points.length - 1; i++) {
    const a = points[i - 1];
    const b = points[i];
    const c = points[i + 1];
    const p1 = b.clone().add(a.clone().sub(b).normalize().multiplyScalar(radius));
    const p2 = b.clone().add(c.clone().sub(b).normalize().multiplyScalar(radius));
    const bend = new THREE.QuadraticBezierCurve3(p1, b, p2);
    for (let k = 0; k <= 14; k++) out.push(bend.getPoint(k / 14));
  }
  out.push(points[points.length - 1].clone());
  return out;
}

const inOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

type Glyph = {
  group: THREE.Group;
  geometry: THREE.TubeGeometry;
  total: number;
  cap: THREE.Mesh;
  start: THREE.Mesh;
  curve: THREE.Curve<THREE.Vector3>;
  closed: boolean;
};

/**
 * The M8C mark: a pearl, colour-shifting monoline "M", figure-eight "8" and open "C" that draw
 * themselves in, with a teal light travelling around the 8. Plain three.js inside an effect, so it
 * lives in its own lazy chunk and cleans up its WebGL context on unmount.
 */
export default function Logo3D({ className }: { className?: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const stage = host.current;
    if (!stage) return;
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    stage.appendChild(renderer.domElement);
    renderer.domElement.style.cssText = "display:block;width:100%;height:100%";

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);

    // A small studio environment gives the pearl colours to shift between.
    const pmrem = new THREE.PMREMGenerator(renderer);
    const env = new THREE.Scene();
    env.background = new THREE.Color(0x070910);
    const panel = (c: number, k: number, w: number, h: number, x: number, y: number, z: number) => {
      const mesh = new THREE.Mesh(
        new THREE.PlaneGeometry(w, h),
        new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide }),
      );
      mesh.position.set(x, y, z);
      mesh.lookAt(0, 0, 0);
      env.add(mesh);
    };
    panel(0xffffff, 8, 12, 3, 0, 8, 3);
    panel(0x2dd4bf, 5, 4, 9, -8, 0, 3);
    panel(0xc084fc, 5, 4, 9, 8, 1, 3);
    panel(0xffd9a0, 4, 9, 2, 0, -6, 4);
    panel(0x7dd3fc, 3, 6, 5, 0, 2, 10);
    panel(0xffffff, 2, 5, 5, -5, 5, -6);
    const envMap = pmrem.fromScene(env, 0.04);
    scene.environment = envMap.texture;

    const pearl = new THREE.MeshPhysicalMaterial({
      color: 0xf4f7fb,
      metalness: 0.35,
      roughness: 0.12,
      clearcoat: 1,
      clearcoatRoughness: 0.05,
      iridescence: 1,
      iridescenceIOR: 1.7,
      iridescenceThicknessRange: [180, 620],
      envMapIntensity: 1.5,
    });

    const makeGlyph = (curve: THREE.Curve<THREE.Vector3>, segments: number, closed: boolean): Glyph => {
      const geometry = new THREE.TubeGeometry(curve, segments, RADIUS, RADIAL_SEGMENTS, closed);
      geometry.setDrawRange(0, 0);
      const group = new THREE.Group();
      group.add(new THREE.Mesh(geometry, pearl));
      const ball = () => new THREE.Mesh(new THREE.SphereGeometry(RADIUS, 40, 30), pearl);
      const cap = ball();
      cap.visible = false;
      const start = ball();
      start.position.copy(curve.getPoint(0));
      start.visible = false;
      group.add(cap, start);
      return { group, geometry, total: geometry.index!.count, cap, start, curve, closed };
    };

    const H = 1.3;
    const V = (x: number, y: number) => new THREE.Vector3(x, y, 0);
    const mCurve = new THREE.CatmullRomCurve3(
      roundPath([V(-1, -H), V(-1, H), V(0, -0.25), V(1, H), V(1, -H)], 0.34),
      false,
      "centripetal",
    );
    const cPoints: THREE.Vector3[] = [];
    for (let i = 0; i <= 60; i++) {
      const a = ((45 + (270 * i) / 60) * Math.PI) / 180;
      cPoints.push(V(1.05 * Math.cos(a), 1.3 * Math.sin(a)));
    }
    const glyphs = [
      makeGlyph(mCurve, 260, false),
      makeGlyph(new FigureEight(), 420, true),
      makeGlyph(new THREE.CatmullRomCurve3(cPoints, false, "centripetal"), 200, false),
    ];
    const xs = [-2.62, 0.1, 2.98];
    const starts = [0.1, 1.0, 2.0];
    const durations = [1.5, 1.7, 1.5];
    const symbol = new THREE.Group();
    glyphs.forEach((g, i) => {
      g.group.position.x = xs[i];
      symbol.add(g.group);
    });
    scene.add(symbol);

    // The glowing bead that travels the 8, with a short fading trail.
    const orb = new THREE.Group();
    orb.add(new THREE.Mesh(new THREE.SphereGeometry(0.21, 32, 24), new THREE.MeshBasicMaterial({ color: 0xd9fffa })));
    orb.add(new THREE.PointLight(0x2dd4bf, 30, 4.5));
    const trail = Array.from({ length: 12 }, (_, i) => {
      const mesh = new THREE.Mesh(
        new THREE.SphereGeometry(0.2 * (1 - i / 12) + 0.03, 16, 12),
        new THREE.MeshBasicMaterial({ color: 0x2dd4bf, transparent: true, opacity: (1 - i / 12) * 0.55 }),
      );
      mesh.visible = false;
      glyphs[1].group.add(mesh);
      return mesh;
    });
    orb.visible = false;
    glyphs[1].group.add(orb);

    const ringPoints = Array.from({ length: 129 }, (_, i) => {
      const a = (i / 128) * Math.PI * 2;
      return new THREE.Vector3(Math.cos(a) * 4.4, 0, Math.sin(a) * 1.6);
    });
    const ring = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints(ringPoints),
      new THREE.LineBasicMaterial({ color: 0x2dd4bf, transparent: true, opacity: 0 }),
    );
    ring.position.y = -1.9;
    symbol.add(ring);

    const key = new THREE.DirectionalLight(0xffffff, 0.8);
    key.position.set(3, 5, 6);
    scene.add(key);

    const resize = () => {
      const w = stage.clientWidth || 1;
      const h = stage.clientHeight || 1;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      const halfWidth = Math.max(8.6, 10.4 / camera.aspect);
      const distance = halfWidth / (2 * Math.tan((camera.fov * Math.PI) / 360));
      camera.position.set(0, 0, distance);
      camera.lookAt(0, 0, 0);
      camera.setViewOffset(w, h, 0, h * 0.03, w, h); // lift the mark so the wordmark fits below
      camera.updateProjectionMatrix();
    };
    window.addEventListener("resize", resize);
    resize();

    let mx = 0;
    let my = 0;
    const onMove = (e: PointerEvent) => {
      mx = e.clientX / window.innerWidth - 0.5;
      my = e.clientY / window.innerHeight - 0.5;
    };
    window.addEventListener("pointermove", onMove);

    const started = performance.now();
    const tmp = new THREE.Vector3();
    let raf = 0;
    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const t = (now - started) / 1000;
      glyphs.forEach((g, i) => {
        const p = Math.min(Math.max((t - starts[i]) / durations[i], 0), 1);
        const e = inOut(p);
        const per = RADIAL_SEGMENTS * 6;
        g.geometry.setDrawRange(0, Math.max(Math.floor((g.total * e) / per) * per, 0));
        g.start.visible = !g.closed && p > 0;
        if (!g.closed) {
          g.cap.visible = p > 0;
          g.curve.getPoint(Math.min(e, 1), g.cap.position);
        } else {
          g.cap.visible = p > 0 && p < 1;
          if (g.cap.visible) g.curve.getPoint(e % 1, g.cap.position);
        }
      });
      const settle = Math.min(t / (END + 0.8), 1);
      symbol.rotation.y = (1 - inOut(settle)) * Math.PI * 1.2 + Math.sin(now * 0.00042) * 0.32 + mx * 0.2;
      symbol.rotation.x = Math.sin(now * 0.0006) * 0.04 + my * 0.08;
      symbol.position.y = Math.sin(now * 0.0011) * 0.05;
      if (t > starts[1] + durations[1]) {
        orb.visible = true;
        const s0 = (now * 0.00013) % 1;
        const loop = glyphs[1].curve;
        loop.getPoint(s0, tmp);
        orb.position.copy(tmp);
        trail.forEach((mesh, i) => {
          mesh.visible = true;
          loop.getPoint((((s0 - (i + 1) * 0.007) % 1) + 1) % 1, tmp);
          mesh.position.copy(tmp);
        });
      }
      ring.material.opacity = Math.min(0.22, Math.max(0, (t - END) * 0.2));
      ring.rotation.y = now * 0.00012;
      renderer.render(scene, camera);
    };
    raf = requestAnimationFrame(frame);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onMove);
      glyphs.forEach((g) => g.geometry.dispose());
      pearl.dispose();
      envMap.dispose();
      pmrem.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
    };
  }, []);

  return <div ref={host} className={className} aria-hidden />;
}
