// True 3D Depth-Displaced Cinema Mesh + Volumetric 3D Particle/VFX Engine for Three.js.
// Converts high-end 3D PBR renders + GPU Depth Anything V2 maps into real parallax 3D scenes
// with PerspectiveCamera orbits, dollies, dynamic energy shaders, Bokeh DOF, and Bloom.
import * as THREE from 'three';

export function buildDepth3DStage(E) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#030814');

  // Aspect 9:16 plane scaled cleanly at z=0 to fill PerspectiveCamera(fov=34) from z=2.85
  const PLANE_W = 1.08, PLANE_H = 1.92;
  const geo = new THREE.PlaneGeometry(PLANE_W, PLANE_H, 180, 320);

  const makeTex = (col = '#030814') => {
    const c = document.createElement('canvas'); c.width = 4; c.height = 4;
    const g = c.getContext('2d'); g.fillStyle = col; g.fillRect(0, 0, 4, 4);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
  };

  const mat = new THREE.ShaderMaterial({
    uniforms: {
      uCol: { value: makeTex() },
      uDepth: { value: makeTex('#808080') },
      uDepthScale: { value: 0.34 },
      uPulse: { value: 0.0 },
      uHotUv: { value: new THREE.Vector2(0.5, 0.5) },
      uHotRadius: { value: 0.16 },
      uHotColor: { value: new THREE.Color('#FF2A3E') },
      uCalmBlend: { value: 0.0 },
      uCalmColor: { value: new THREE.Color('#38BDF8') },
      uTime: { value: 0.0 },
    },
    vertexShader: `
      uniform sampler2D uDepth;
      uniform float uDepthScale;
      varying vec2 vUv;
      varying float vD;
      void main() {
        vUv = uv;
        float d = texture2D(uDepth, uv).r;
        vD = d;
        vec3 pos = position;
        pos.z += (d - 0.35) * uDepthScale;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uCol;
      uniform float uPulse;
      uniform vec2 uHotUv;
      uniform float uHotRadius;
      uniform vec3 uHotColor;
      uniform float uCalmBlend;
      uniform vec3 uCalmColor;
      uniform float uTime;
      varying vec2 vUv;
      varying float vD;

      void main() {
        vec4 c = texture2D(uCol, vUv);
        // Subtle glowing localized 3D energy pulse (heartbeat / ACC activation / healing shift)
        vec2 duv = vUv - uHotUv;
        duv.y *= 1.7778;
        float dist = length(duv);
        float glow = exp(-(dist * dist) / max(0.002, uHotRadius * uHotRadius));

        // When calming, shift strong crimson areas smoothly toward tranquil blue-cyan
        float redMask = clamp((c.r - max(c.g, c.b) * 1.18) * 3.0, 0.0, 1.0);
        vec3 cooled = mix(c.rgb, uCalmColor * (0.45 + 0.65 * glow + 0.18 * uPulse), redMask * uCalmBlend);

        vec3 tint = mix(uHotColor, uCalmColor, uCalmBlend);
        vec3 finalCol = cooled + tint * glow * (0.28 + 0.42 * uPulse);
        gl_FragColor = vec4(finalCol, 1.0);
      }
    `,
  });

  const mesh = new THREE.Mesh(geo, mat);
  mesh.scale.setScalar(1.06); // Slight overscan prevents borders peeking during 3D parallax orbits
  scene.add(mesh);

  // Floating 3D volumetric neuro-particles orbiting in front of the displaced mesh
  const N = 140;
  const pPos = new Float32Array(N * 3);
  const pSeeds = [];
  for (let i = 0; i < N; i++) {
    pPos[i * 3] = (Math.random() - 0.5) * 1.3;
    pPos[i * 3 + 1] = (Math.random() - 0.5) * 2.0;
    pPos[i * 3 + 2] = 0.08 + Math.random() * 0.55;
    pSeeds.push([pPos[i * 3], pPos[i * 3 + 1], pPos[i * 3 + 2], 0.4 + Math.random() * 1.2]);
  }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
  const pMat = new THREE.PointsMaterial({
    color: '#60A5FA',
    size: 0.014,
    transparent: true,
    opacity: 0.65,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const pts = new THREE.Points(pGeo, pMat);
  scene.add(pts);

  // Dynamic 3D energy pulse rings in front of hotspot
  const ringGeo = new THREE.RingGeometry(0.055, 0.068, 48);
  const ringMat = new THREE.MeshBasicMaterial({
    color: '#FF3B4E',
    transparent: true,
    opacity: 0.0,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const ring = new THREE.Mesh(ringGeo, ringMat);
  scene.add(ring);

  const texCache = new Map();
  const toTex = (img, isCol = true) => {
    if (!img) return null;
    if (texCache.has(img)) return texCache.get(img);
    const t = new THREE.Texture(img);
    t.colorSpace = isCol ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.minFilter = THREE.LinearFilter;
    t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
    texCache.set(img, t);
    return t;
  };

  return {
    scene,
    mesh,
    ring,
    set(colImg, depthImg, {
      t = 0,
      depthScale = 0.36,
      pulse = 0.0,
      hotUv = [0.5, 0.52],
      hotRadius = 0.16,
      hotColor = '#FF2A3E',
      calmBlend = 0.0,
      particleCol = '#60A5FA',
      particleOpacity = 0.55,
      ringExpand = 0.0,
    } = {}) {
      const ct = toTex(colImg, true), dt = toTex(depthImg, false);
      if (ct) mat.uniforms.uCol.value = ct;
      if (dt) mat.uniforms.uDepth.value = dt;
      mat.uniforms.uDepthScale.value = depthScale;
      mat.uniforms.uPulse.value = pulse;
      mat.uniforms.uHotUv.value.set(hotUv[0], hotUv[1]);
      mat.uniforms.uHotRadius.value = hotRadius;
      mat.uniforms.uHotColor.value.set(hotColor);
      mat.uniforms.uCalmBlend.value = calmBlend;
      mat.uniforms.uTime.value = t;

      pMat.color.set(particleCol);
      pMat.opacity = particleOpacity;
      const arr = pGeo.attributes.position.array;
      for (let i = 0; i < N; i++) {
        const [bx, by, bz, sp] = pSeeds[i];
        arr[i * 3] = bx + Math.sin(t * sp + i) * 0.04;
        arr[i * 3 + 1] = by + Math.cos(t * 0.7 * sp + i) * 0.05;
        arr[i * 3 + 2] = bz;
      }
      pGeo.attributes.position.needsUpdate = true;

      if (ringExpand > 0.01) {
        ring.visible = true;
        ring.position.set((hotUv[0] - 0.5) * PLANE_W, (hotUv[1] - 0.5) * PLANE_H, 0.25);
        ring.scale.setScalar(0.6 + ringExpand * 2.8);
        ringMat.opacity = (1.0 - ringExpand) * 0.65;
        ringMat.color.set(hotColor).lerp(new THREE.Color('#38BDF8'), calmBlend);
      } else {
        ring.visible = false;
      }
    },
  };
}
