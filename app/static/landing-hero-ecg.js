/**
 * Hero ECG — static path, progressive draw only.
 * Real depth: start near camera (in-your-face), end far (tiny). worldUnits taper.
 * Timeline ~7s draw → 0.6s blank → repeat.
 */
import * as THREE from "three";
import { Line2 } from "three/addons/lines/Line2.js";
import { LineGeometry } from "three/addons/lines/LineGeometry.js";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";

const COLORS = {
  blue: new THREE.Color("#2960E2"),
  green: new THREE.Color("#3DDC97"),
  violet: new THREE.Color("#9670FC"),
  red: new THREE.Color("#B4231C"),
  redSoft: new THREE.Color("#E85A6A"),
};

/** Desktop screen UV */
const START_UV_DESK = { x: 0.03, y: 0.88 };
const END_UV_DESK = { x: 0.9, y: 0.22 };
/** Mobile: bottom half */
const START_UV_MOB = { x: 0.05, y: 0.94 };
const END_UV_MOB = { x: 0.9, y: 0.56 };

/** Camera-space distance along view ray (near = nose, far = horizon) */
const NEAR_DIST = 2.7;
const FAR_DIST = 36;

/** Timeline (seconds) */
const T_NORMAL_END = 3.5;
const T_ANOMALY_END = 5.0;
const T_DECAY_END = 5.5;
const T_CALLOUT_DETECT = T_NORMAL_END; // purple starts (~3.5s)
const T_CALLOUT_ALERT = 4.0; // mid-anomaly alert
const T_DRAW_END = 7.0;
const T_BLANK = 0.6;
const CYCLE = T_DRAW_END + T_BLANK;

const P_NORMAL = T_NORMAL_END / T_DRAW_END;
const P_ANOMALY = T_ANOMALY_END / T_DRAW_END;
const P_DECAY = T_DECAY_END / T_DRAW_END;
const P_FLAT = P_DECAY;

function isMobile() {
  return window.matchMedia("(max-width: 720px)").matches;
}

function prefersReducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * Logo-style pulse motif (one cycle):
 * flat → mid bump → tall spike + deep V → small bump → flat
 */
function logoPulse(phase, amp) {
  const p = ((phase % 1) + 1) % 1;
  // lead-in baseline
  if (p < 0.1) return 0;
  // first medium peak
  if (p < 0.18) {
    const u = (p - 0.1) / 0.08;
    return amp * 0.55 * Math.sin(u * Math.PI);
  }
  if (p < 0.22) return 0;
  // main spike: sharp up
  if (p < 0.28) {
    const u = (p - 0.22) / 0.06;
    return amp * (0.15 + 1.05 * u);
  }
  // deep V (down through baseline)
  if (p < 0.34) {
    const u = (p - 0.28) / 0.06;
    return amp * (1.2 - 2.05 * u); // 1.2 → -0.85
  }
  // recover to baseline
  if (p < 0.4) {
    const u = (p - 0.34) / 0.06;
    return amp * (-0.85 + 0.85 * u);
  }
  // trailing small peak
  if (p < 0.5) {
    const u = (p - 0.4) / 0.1;
    return amp * 0.42 * Math.sin(u * Math.PI);
  }
  return 0;
}

/**
 * Perspective compensation: world amp grows with distance so
 * blue→green beats read as the SAME screen size (healthy ads).
 */
function screenMatchedAmp(t, nearAmp) {
  const dist = THREE.MathUtils.lerp(NEAR_DIST, FAR_DIST, t);
  return nearAmp * (dist / NEAR_DIST);
}

function pulseAt(t, nearAmp) {
  // Healthy band: constant visual pulse size (not shrinking toward purple)
  if (t < P_NORMAL) {
    const u = t / P_NORMAL;
    return logoPulse(u * 7.2, screenMatchedAmp(t, nearAmp));
  }
  // Purple: anomaly — weaker, irregular flutter (smaller than healthy)
  if (t < P_ANOMALY) {
    const u = (t - P_NORMAL) / (P_ANOMALY - P_NORMAL);
    const amp = screenMatchedAmp(t, nearAmp) * 0.42;
    let y = 0;
    y += logoPulse(u * 2.6 + 0.08, amp);
    y += amp * 0.55 * Math.sin(u * 28.0) * Math.sin(u * 11.0);
    y -= amp * 0.35 * Math.exp(-Math.pow((u - 0.55) / 0.06, 2));
    y += logoPulse(u * 3.1 + 0.4, amp * 0.75);
    const cap = amp * 1.15;
    return Math.max(-cap, Math.min(cap, y));
  }
  // Red onset: collapse toward flatline
  if (t < P_DECAY) {
    const u = (t - P_ANOMALY) / (P_DECAY - P_ANOMALY);
    const amp = screenMatchedAmp(P_ANOMALY, nearAmp) * 0.35;
    return amp * Math.pow(1 - u, 2.6);
  }
  return 0;
}

function colorAt(t, out) {
  // Narrative: healthy (blue→green) → anomaly (violet) → cost rise (red)
  if (t < P_NORMAL) {
    out.copy(COLORS.blue).lerp(COLORS.green, t / P_NORMAL);
    out.multiplyScalar(1.05); // keep healthy band vivid
  } else if (t < P_ANOMALY) {
    const u = (t - P_NORMAL) / (P_ANOMALY - P_NORMAL);
    out.copy(COLORS.violet).lerp(COLORS.red, Math.min(1, u * 1.15));
    out.multiplyScalar(1.0);
  } else if (t < P_DECAY) {
    out.copy(COLORS.red).lerp(COLORS.redSoft, (t - P_ANOMALY) / (P_DECAY - P_ANOMALY));
  } else {
    out.copy(COLORS.redSoft);
  }
  return out;
}

function initHeroEcg(root) {
  const canvas = root.querySelector("#heroEcgCanvas");
  if (!canvas) return;

  const mobile = isMobile();
  const reduced = prefersReducedMotion();
  const pointCount = mobile ? 220 : 420;
  const dprCap = mobile ? 1.25 : 1.85;
  const startUV = mobile ? START_UV_MOB : START_UV_DESK;
  const endUV = mobile ? END_UV_MOB : END_UV_DESK;
  // Near-camera pulse height; farther points are scaled up to match on screen
  const nearAmp = mobile ? 0.2 : 0.28;

  const calloutDefs = [
    {
      el: root.querySelector('[data-callout="detect"]'),
      showAt: T_CALLOUT_DETECT,
      // Mid-purple anomaly band — sit under the jittery segment
      pathT: P_NORMAL + (P_ANOMALY - P_NORMAL) * 0.35,
      below: true,
      nudgeX: mobile ? 10 : 18,
      nudgeY: mobile ? 10 : 12,
    },
    {
      el: root.querySelector('[data-callout="alert"]'),
      showAt: T_CALLOUT_ALERT,
      pathT: P_FLAT, // red / flatline start
      below: false,
      nudgeX: mobile ? 12 : 28,
      nudgeY: mobile ? 10 : 14,
    },
  ].filter((c) => c.el);

  const scene = new THREE.Scene();
  // Wider FOV exaggerates near/far scale
  const camera = new THREE.PerspectiveCamera(52, 1, 0.05, 200);
  const camBase = new THREE.Vector3(0, 0.15, 0);
  const camLook = new THREE.Vector3(4.5, 1.35, -18);
  camera.position.copy(camBase);
  camera.lookAt(camLook);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    antialias: !mobile,
    alpha: true,
    powerPreference: "high-performance",
  });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const resolution = new THREE.Vector2(1, 1);
  const worldStart = new THREE.Vector3();
  const worldEnd = new THREE.Vector3();
  const flatStart = new THREE.Vector3();
  const pathDir = new THREE.Vector3();
  const pathPerp = new THREE.Vector3();
  const camUp = new THREE.Vector3();
  const camRight = new THREE.Vector3();
  const viewFwd = new THREE.Vector3();
  const tmpV = new THREE.Vector3();
  const tmpC = new THREE.Color();
  const tipWorld = new THREE.Vector3();
  const ndc = new THREE.Vector3();
  const rayDir = new THREE.Vector3();
  const pathAcross = new THREE.Vector3();
  const gridOrigin = new THREE.Vector3();

  const anchorCam = camera.clone();
  let gridGroup = null;

  function syncAnchorCam() {
    anchorCam.position.copy(camBase);
    anchorCam.lookAt(camLook);
    anchorCam.aspect = camera.aspect;
    anchorCam.fov = camera.fov;
    anchorCam.near = camera.near;
    anchorCam.far = camera.far;
    anchorCam.updateProjectionMatrix();
    anchorCam.updateMatrixWorld(true);
    anchorCam.matrixWorldInverse.copy(anchorCam.matrixWorld).invert();
  }

  /** Place a screen UV point at a real camera distance (depth). */
  function placeAtDepth(u, v, dist, target) {
    // Must not reuse `target` as scratch — callers pass tmpV as target.
    rayDir.set(u * 2 - 1, -(v * 2 - 1), 0.5).unproject(anchorCam);
    rayDir.sub(camBase).normalize();
    target.copy(camBase).addScaledVector(rayDir, dist);
    return target;
  }

  function refreshAnchors() {
    syncAnchorCam();
    placeAtDepth(startUV.x, startUV.y, NEAR_DIST, worldStart);
    placeAtDepth(endUV.x, endUV.y, FAR_DIST, worldEnd);

    const flatU = startUV.x + (endUV.x - startUV.x) * P_FLAT;
    const flatV = startUV.y + (endUV.y - startUV.y) * P_FLAT;
    const flatDist = THREE.MathUtils.lerp(NEAR_DIST, FAR_DIST, P_FLAT);
    placeAtDepth(flatU, flatV, flatDist, flatStart);

    pathDir.copy(worldEnd).sub(worldStart).normalize();
    // Screen-up perpendicular from camera basis
    viewFwd.copy(camLook).sub(camBase).normalize();
    camUp.set(0, 1, 0);
    camRight.crossVectors(viewFwd, camUp).normalize();
    camUp.crossVectors(camRight, viewFwd).normalize();
    pathPerp.copy(camUp);
    // Keep a bit of camRight so spikes read against the diagonal
    pathPerp.addScaledVector(camRight, mobile ? -0.08 : -0.12).normalize();
    pathAcross.crossVectors(pathDir, pathPerp).normalize();
  }

  function disposeGrid() {
    if (!gridGroup) return;
    scene.remove(gridGroup);
    gridGroup.traverse((obj) => {
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) obj.material.dispose();
    });
    gridGroup = null;
  }

  /** Floor + wall ECG grids in 3D (room corner matching waveform perspective) */
  function buildGrid() {
    disposeGrid();
    if (!pathDir.lengthSq() || !pathAcross.lengthSq() || !pathPerp.lengthSq()) return;

    const alongLen = worldStart.distanceTo(worldEnd) * (mobile ? 1.12 : 1.22);
    const acrossLen = mobile ? 2.4 : 4.2;
    const wallH = mobile ? 2.6 : 4.4;
    const cols = mobile ? 14 : 22; // along depth
    const floorRows = mobile ? 8 : 12;
    const wallRows = mobile ? 8 : 12;
    const majorEvery = 4;

    // Floor sits slightly under the waveform; wall rises from the left seam
    gridOrigin
      .copy(worldStart)
      .addScaledVector(pathDir, -alongLen * 0.06)
      .addScaledVector(pathPerp, -0.22)
      .addScaledVector(pathAcross, -acrossLen * 0.5);

    const floorMinor = [];
    const floorMajor = [];
    const wallMinor = [];
    const wallMajor = [];
    const pushSeg = (arr, ax, ay, az, bx, by, bz) => {
      arr.push(ax, ay, az, bx, by, bz);
    };

    // —— Floor (pathDir × pathAcross) ——
    for (let i = 0; i <= cols; i++) {
      const a = (i / cols) * alongLen;
      const dest = i % majorEvery === 0 ? floorMajor : floorMinor;
      const x0 = gridOrigin.x + pathDir.x * a;
      const y0 = gridOrigin.y + pathDir.y * a;
      const z0 = gridOrigin.z + pathDir.z * a;
      pushSeg(
        dest,
        x0,
        y0,
        z0,
        x0 + pathAcross.x * acrossLen,
        y0 + pathAcross.y * acrossLen,
        z0 + pathAcross.z * acrossLen
      );
    }
    for (let j = 0; j <= floorRows; j++) {
      const b = (j / floorRows) * acrossLen;
      const dest = j % majorEvery === 0 ? floorMajor : floorMinor;
      const x0 = gridOrigin.x + pathAcross.x * b;
      const y0 = gridOrigin.y + pathAcross.y * b;
      const z0 = gridOrigin.z + pathAcross.z * b;
      pushSeg(
        dest,
        x0,
        y0,
        z0,
        x0 + pathDir.x * alongLen,
        y0 + pathDir.y * alongLen,
        z0 + pathDir.z * alongLen
      );
    }

    // —— Wall (pathDir × pathPerp) at left floor seam ——
    for (let i = 0; i <= cols; i++) {
      const a = (i / cols) * alongLen;
      const dest = i % majorEvery === 0 ? wallMajor : wallMinor;
      const x0 = gridOrigin.x + pathDir.x * a;
      const y0 = gridOrigin.y + pathDir.y * a;
      const z0 = gridOrigin.z + pathDir.z * a;
      pushSeg(
        dest,
        x0,
        y0,
        z0,
        x0 + pathPerp.x * wallH,
        y0 + pathPerp.y * wallH,
        z0 + pathPerp.z * wallH
      );
    }
    for (let j = 0; j <= wallRows; j++) {
      const h = (j / wallRows) * wallH;
      const dest = j % majorEvery === 0 ? wallMajor : wallMinor;
      const x0 = gridOrigin.x + pathPerp.x * h;
      const y0 = gridOrigin.y + pathPerp.y * h;
      const z0 = gridOrigin.z + pathPerp.z * h;
      pushSeg(
        dest,
        x0,
        y0,
        z0,
        x0 + pathDir.x * alongLen,
        y0 + pathDir.y * alongLen,
        z0 + pathDir.z * alongLen
      );
    }

    gridGroup = new THREE.Group();
    const mk = (arr, color, opacity) => {
      if (arr.length < 6) return;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.Float32BufferAttribute(arr, 3));
      const mat = new THREE.LineBasicMaterial({
        color,
        transparent: true,
        opacity,
        depthWrite: false,
        toneMapped: false,
      });
      const segs = new THREE.LineSegments(geo, mat);
      segs.frustumCulled = false;
      gridGroup.add(segs);
    };
    mk(floorMinor, 0x2960e2, mobile ? 0.11 : 0.15);
    mk(floorMajor, 0x4de3ce, mobile ? 0.2 : 0.26);
    mk(wallMinor, 0x2960e2, mobile ? 0.1 : 0.14);
    mk(wallMajor, 0x9670fc, mobile ? 0.18 : 0.24);
    scene.add(gridGroup);
  }

  const fullPos = new Float32Array(pointCount * 3);
  const fullCol = new Float32Array(pointCount * 3);
  const flatIndex0 = () => Math.floor(P_FLAT * (pointCount - 1));

  function rebuildStaticPath() {
    refreshAnchors();
    for (let i = 0; i < pointCount; i++) {
      const t = i / (pointCount - 1);
      if (t < P_FLAT) {
        // Depth-lerped baseline (real 3D recession) + pulse
        const dist = THREE.MathUtils.lerp(NEAR_DIST, FAR_DIST, t);
        const u = startUV.x + (endUV.x - startUV.x) * t;
        const v = startUV.y + (endUV.y - startUV.y) * t;
        placeAtDepth(u, v, dist, tmpV);
        tmpV.addScaledVector(pathPerp, pulseAt(t, nearAmp));
      } else {
        const u = (t - P_FLAT) / (1 - P_FLAT);
        // Flatline follows depth chord → straight-ish on screen, receding
        tmpV.lerpVectors(flatStart, worldEnd, u);
      }
      fullPos[i * 3] = tmpV.x;
      fullPos[i * 3 + 1] = tmpV.y;
      fullPos[i * 3 + 2] = tmpV.z;
      colorAt(t, tmpC);
      fullCol[i * 3] = tmpC.r;
      fullCol[i * 3 + 1] = tmpC.g;
      fullCol[i * 3 + 2] = tmpC.b;
    }
  }

  /**
   * worldUnits:true → same world width reads huge near, tiny far (~8–12:1 on screen).
   * Glow ≤ 1.5× core, opacity ~30% of old bloom.
   */
  // Thinner stroke — near still reads closer via perspective, not a blue blob
  const worldCore = mobile ? 0.038 : 0.052;
  const worldGlow = worldCore * 1.4;
  const glowOp = 0.07;

  const preFlatSegs = [];
  let flatLine = null;
  let flatGeo = null;
  let flatMat = null;

  function disposeLines() {
    preFlatSegs.forEach(({ geo, mat, line }) => {
      scene.remove(line);
      mat.dispose();
      geo.dispose();
    });
    preFlatSegs.length = 0;
    if (flatLine) {
      scene.remove(flatLine);
      flatGeo.dispose();
      flatMat.dispose();
      flatLine = null;
    }
  }

  function addWorldLine(i0, i1, width, opacity, additive) {
    const n = i1 - i0 + 1;
    if (n < 2) return;
    const pos = new Float32Array(n * 3);
    const col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const src = (i0 + i) * 3;
      pos[i * 3] = fullPos[src];
      pos[i * 3 + 1] = fullPos[src + 1];
      pos[i * 3 + 2] = fullPos[src + 2];
      col[i * 3] = fullCol[src];
      col[i * 3 + 1] = fullCol[src + 1];
      col[i * 3 + 2] = fullCol[src + 2];
    }
    const geo = new LineGeometry();
    geo.setPositions(pos);
    geo.setColors(col);
    const mat = new LineMaterial({
      color: 0xffffff,
      linewidth: width,
      vertexColors: true,
      transparent: true,
      opacity,
      depthWrite: false,
      blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
      resolution,
      worldUnits: true,
    });
    const line = new Line2(geo, mat);
    line.frustumCulled = false;
    line.computeLineDistances();
    scene.add(line);
    preFlatSegs.push({ geo, mat, line, i0, i1, pos, col });
  }

  function buildLines() {
    disposeLines();
    const iFlat = flatIndex0();

    // One continuous pre-flat path — perspective does the taper
    addWorldLine(0, iFlat, worldGlow, glowOp, true);
    addWorldLine(0, iFlat, worldCore, 0.98, false);

    // Flatline: fixed screen px (readable at distance), no world fade
    const i0 = iFlat;
    const i1 = pointCount - 1;
    const n = i1 - i0 + 1;
    const fpos = new Float32Array(n * 3);
    const fcol = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const src = (i0 + i) * 3;
      fpos[i * 3] = fullPos[src];
      fpos[i * 3 + 1] = fullPos[src + 1];
      fpos[i * 3 + 2] = fullPos[src + 2];
      fcol[i * 3] = fullCol[src];
      fcol[i * 3 + 1] = fullCol[src + 1];
      fcol[i * 3 + 2] = fullCol[src + 2];
    }
    flatGeo = new LineGeometry();
    flatGeo.setPositions(fpos);
    flatGeo.setColors(fcol);
    flatMat = new LineMaterial({
      color: 0xffffff,
      linewidth: mobile ? 3.2 : 3.8,
      vertexColors: true,
      transparent: true,
      opacity: 0.95,
      depthWrite: false,
      blending: THREE.NormalBlending,
      resolution,
      worldUnits: false,
    });
    flatLine = new Line2(flatGeo, flatMat);
    flatLine.frustumCulled = false;
    flatLine.computeLineDistances();
    flatLine.visible = false;
    scene.add(flatLine);
    flatLine.userData = { i0, i1, pos: fpos, col: fcol };
  }

  function applyDrawProgress(revealT) {
    const blank = revealT < 0;
    const iDraw = blank ? -1 : Math.floor(revealT * (pointCount - 1));
    const iFlat = flatIndex0();

    preFlatSegs.forEach((seg) => {
      const n = seg.i1 - seg.i0 + 1;
      let last = -1;
      for (let i = 0; i < n; i++) {
        const gi = seg.i0 + i;
        if (gi <= iDraw) {
          const src = gi * 3;
          seg.pos[i * 3] = fullPos[src];
          seg.pos[i * 3 + 1] = fullPos[src + 1];
          seg.pos[i * 3 + 2] = fullPos[src + 2];
          seg.col[i * 3] = fullCol[src];
          seg.col[i * 3 + 1] = fullCol[src + 1];
          seg.col[i * 3 + 2] = fullCol[src + 2];
          last = i;
        } else if (last >= 0) {
          seg.pos[i * 3] = seg.pos[last * 3];
          seg.pos[i * 3 + 1] = seg.pos[last * 3 + 1];
          seg.pos[i * 3 + 2] = seg.pos[last * 3 + 2];
          seg.col[i * 3] = seg.col[last * 3];
          seg.col[i * 3 + 1] = seg.col[last * 3 + 1];
          seg.col[i * 3 + 2] = seg.col[last * 3 + 2];
        } else {
          seg.pos[i * 3] = fullPos[0];
          seg.pos[i * 3 + 1] = fullPos[1];
          seg.pos[i * 3 + 2] = fullPos[2];
        }
      }
      seg.geo.setPositions(seg.pos);
      seg.geo.setColors(seg.col);
      seg.line.visible = !blank && iDraw >= seg.i0;
      seg.line.computeLineDistances();
    });

    if (flatLine) {
      const ud = flatLine.userData;
      const n = ud.i1 - ud.i0 + 1;
      let last = -1;
      for (let i = 0; i < n; i++) {
        const gi = ud.i0 + i;
        if (gi <= iDraw) {
          const src = gi * 3;
          ud.pos[i * 3] = fullPos[src];
          ud.pos[i * 3 + 1] = fullPos[src + 1];
          ud.pos[i * 3 + 2] = fullPos[src + 2];
          ud.col[i * 3] = fullCol[src];
          ud.col[i * 3 + 1] = fullCol[src + 1];
          ud.col[i * 3 + 2] = fullCol[src + 2];
          last = i;
        } else if (last >= 0) {
          ud.pos[i * 3] = ud.pos[last * 3];
          ud.pos[i * 3 + 1] = ud.pos[last * 3 + 1];
          ud.pos[i * 3 + 2] = ud.pos[last * 3 + 2];
          ud.col[i * 3] = ud.col[last * 3];
          ud.col[i * 3 + 1] = ud.col[last * 3 + 1];
          ud.col[i * 3 + 2] = ud.col[last * 3 + 2];
        } else {
          ud.pos[i * 3] = fullPos[iFlat * 3];
          ud.pos[i * 3 + 1] = fullPos[iFlat * 3 + 1];
          ud.pos[i * 3 + 2] = fullPos[iFlat * 3 + 2];
        }
      }
      flatGeo.setPositions(ud.pos);
      flatGeo.setColors(ud.col);
      flatLine.visible = !blank && iDraw >= iFlat;
      flatLine.computeLineDistances();
    }
  }

  let cycleStart = performance.now() / 1000;
  let raf = 0;
  // Parallax target / smoothed — adds depth without snapping
  const mouse = { x: 0, y: 0 };
  const mouseSmooth = { x: 0, y: 0 };
  const PARALLAX = mobile
    ? { posX: 0.1, posY: 0.05, lookX: 0.08, lookY: 0.04, ease: 0.08 }
    : { posX: 0.22, posY: 0.1, lookX: 0.16, lookY: 0.07, ease: 0.07 };

  calloutDefs.forEach((c) => {
    c.faceEl = c.el.querySelector(".hero__callout-face");
    c.isoEl = c.el.querySelector(".hero__callout-iso");
    c.tipOff = { x: 35, y: c.below ? 0 : 82, ready: false };
  });

  function pathPointAt(t, out) {
    if (t <= P_FLAT) {
      const dist = THREE.MathUtils.lerp(NEAR_DIST, FAR_DIST, t);
      const u = startUV.x + (endUV.x - startUV.x) * t;
      const v = startUV.y + (endUV.y - startUV.y) * t;
      placeAtDepth(u, v, dist, out);
    } else {
      const u = (t - P_FLAT) / Math.max(0.001, 1 - P_FLAT);
      out.lerpVectors(flatStart, worldEnd, u);
    }
    return out;
  }

  function measureTipOffset(c) {
    if (!c.el || !c.faceEl) return;
    const prev = c.el.style.transform;
    const prevAnim = c.isoEl ? c.isoEl.style.animation : "";
    c.el.classList.add("is-on");
    c.el.style.transform = "translate3d(0px, 0px, 0)";
    if (c.isoEl) c.isoEl.style.animation = "none";
    void c.el.offsetHeight;
    const cr = c.el.getBoundingClientRect();
    const fr = c.faceEl.getBoundingClientRect();
    c.tipOff.x = fr.left + fr.width * 0.35 - cr.left;
    c.tipOff.y = c.below ? fr.top - cr.top : fr.bottom - cr.top;
    c.tipOff.ready = true;
    c.el.style.setProperty("--callout-tip-x", `${c.tipOff.x}px`);
    c.el.style.setProperty("--callout-tip-y", `${c.tipOff.y}px`);
    if (c.isoEl) c.isoEl.style.animation = prevAnim;
    c.el.style.transform = prev;
  }

  function updateCallouts(elapsed, drawing) {
    const rect = root.getBoundingClientRect();
    calloutDefs.forEach((c) => {
      const show = drawing && elapsed >= c.showAt;
      if (!show) {
        c.el.classList.remove("is-on");
        return;
      }
      if (!c.tipOff.ready) measureTipOffset(c);

      pathPointAt(c.pathT, tipWorld);
      ndc.copy(tipWorld).project(camera);
      if (ndc.z >= 1) {
        c.el.classList.remove("is-on");
        return;
      }

      const tipX = (ndc.x * 0.5 + 0.5) * rect.width;
      const tipY = (-ndc.y * 0.5 + 0.5) * rect.height;

      let boxX;
      let boxY;
      if (c.below) {
        // Tip at top of bubble → sit under the waveform
        boxX = tipX - c.tipOff.x + c.nudgeX;
        boxY = tipY + c.nudgeY;
      } else {
        boxX = tipX - c.tipOff.x + c.nudgeX;
        boxY = tipY - c.tipOff.y - c.nudgeY;
      }

      if (c.below) {
        // Detect: under purple band, same X as the anomaly segment
        if (mobile) {
          boxX = Math.min(rect.width * 0.72 - c.tipOff.x, Math.max(rect.width * 0.28, boxX));
          boxY = Math.min(rect.height * 0.92, Math.max(rect.height * 0.55, boxY));
        } else {
          boxX = Math.max(rect.width * 0.38, Math.min(rect.width * 0.62 - c.tipOff.x, boxX));
          boxY = Math.max(rect.height * 0.55, Math.min(rect.height * 0.82, boxY));
        }
      } else {
        // Alert: above red / flatline start
        if (mobile) {
          boxX = Math.min(rect.width * 0.78 - c.tipOff.x, Math.max(rect.width * 0.4, boxX));
          boxY = Math.min(rect.height * 0.42, Math.max(rect.height * 0.08, boxY));
        } else {
          const clearLeft = Math.min(rect.width * 0.72, Math.max(560, rect.width * 0.58));
          boxX = Math.max(clearLeft, Math.min(rect.width * 0.9 - c.tipOff.x, boxX));
          boxY = Math.max(rect.height * 0.1, Math.min(rect.height * 0.42, boxY));
        }
      }

      c.el.style.transform = `translate3d(${boxX}px, ${boxY}px, 0)`;
      c.el.classList.add("is-on");
    });
  }

  function resize() {
    const rect = root.getBoundingClientRect();
    const w = Math.max(1, Math.floor(rect.width));
    const h = Math.max(1, Math.floor(rect.height));
    const dpr = Math.min(window.devicePixelRatio || 1, dprCap);
    renderer.setPixelRatio(dpr);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    resolution.set(w, h);
    rebuildStaticPath();
    buildGrid();
    buildLines();
    preFlatSegs.forEach(({ mat }) => mat.resolution.set(w, h));
    if (flatMat) flatMat.resolution.set(w, h);
    calloutDefs.forEach((c) => {
      c.tipOff.ready = false;
    });

    if (reduced) {
      applyDrawProgress(1);
      updateCallouts(T_DRAW_END, true);
    }
  }

  function onPointer(e) {
    const rect = root.getBoundingClientRect();
    // Normalize to -1..1 relative to hero; outside → ease back to center
    const inside =
      e.clientX >= rect.left &&
      e.clientX <= rect.right &&
      e.clientY >= rect.top &&
      e.clientY <= rect.bottom;
    if (!inside) {
      mouse.x = 0;
      mouse.y = 0;
      return;
    }
    mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    mouse.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1);
  }

  function tick() {
    const now = performance.now() / 1000;
    let elapsed = now - cycleStart;
    if (elapsed >= CYCLE) {
      const n = Math.floor(elapsed / CYCLE);
      cycleStart += n * CYCLE;
      elapsed = now - cycleStart;
    }

    let revealT;
    let drawing = true;
    if (elapsed >= T_DRAW_END) {
      revealT = -1;
      drawing = false;
    } else {
      revealT = elapsed / T_DRAW_END;
    }

    // Smooth parallax: near end shifts more → stronger 3D read
    const k = PARALLAX.ease;
    mouseSmooth.x += (mouse.x - mouseSmooth.x) * k;
    mouseSmooth.y += (mouse.y - mouseSmooth.y) * k;
    camera.position.x = camBase.x + mouseSmooth.x * PARALLAX.posX;
    camera.position.y = camBase.y + mouseSmooth.y * PARALLAX.posY;
    camera.position.z = camBase.z;
    camera.lookAt(
      camLook.x + mouseSmooth.x * PARALLAX.lookX,
      camLook.y + mouseSmooth.y * PARALLAX.lookY,
      camLook.z
    );

    applyDrawProgress(revealT);
    updateCallouts(elapsed, drawing);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(tick);
  }

  rebuildStaticPath();
  buildGrid();
  buildLines();
  resize();

  window.addEventListener("resize", resize);

  if (reduced) {
    applyDrawProgress(1);
    updateCallouts(T_DRAW_END, true);
    renderer.render(scene, camera);
  } else {
    window.addEventListener("pointermove", onPointer, { passive: true });
    applyDrawProgress(0);
    updateCallouts(0, false);
    renderer.render(scene, camera);
    raf = requestAnimationFrame(tick);
  }
}

const root = document.querySelector(".hero__vital");
if (root) initHeroEcg(root);
