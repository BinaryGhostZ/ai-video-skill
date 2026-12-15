// Cinema True-3D Depth Engine v2 for Three.js:
// - Independent Foreground / Background 3D split layers (real parallax without background warp)
// - Normal-mapped Fresnel Rim Light, Key Light & Subsurface Energy Glow from GPU depth maps
// - Travelling 3D neural action-potential impulses along CatmullRom spline TubeGeometry axons
// - Soft radial-gradient bokeh 3D particles & weighted handheld/trauma camera rig
import * as THREE from 'three';

function makeSolidTex(col = '#030814', isCol = true) {
  const c = document.createElement('canvas'); c.width = 4; c.height = 4;
  const g = c.getContext('2d'); g.fillStyle = col; g.fillRect(0, 0, 4, 4);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = isCol ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  return t;
}

function makeGlowSpriteTex() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 64;
  const g = c.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0.0, 'rgba(255,255,255,1.0)');
  gr.addColorStop(0.28, 'rgba(255,255,255,0.75)');
  gr.addColorStop(0.65, 'rgba(255,255,255,0.18)');
  gr.addColorStop(1.0, 'rgba(255,255,255,0.0)');
  g.fillStyle = gr;
  g.fillRect(0, 0, 64, 64);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function buildTractMesh(pts, radius = 0.0065) {
  const curve = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(p[0], p[1], p[2])));
  const geo = new THREE.TubeGeometry(curve, 56, radius, 8, false);
  const mat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: {
      uTime: { value: 0 },
      uSpeed: { value: 1.4 },
      uPhase: { value: 0 },
      uColor: { value: new THREE.Color('#FF3B4E') },
      uCoreCol: { value: new THREE.Color('#FFF3B0') },
      uOpacity: { value: 0.0 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uSpeed;
      uniform float uPhase;
      uniform vec3 uColor;
      uniform vec3 uCoreCol;
      uniform float uOpacity;
      varying vec2 vUv;
      void main() {
        // Subtle base axon filament + bright action-potential packet racing along u (vUv.x: 0->1)
        float wavePos = fract(vUv.x * 1.4 - uTime * uSpeed + uPhase);
        float pulse = exp(-pow((wavePos - 0.5) * 7.5, 2.0));
        float wavePos2 = fract(vUv.x * 1.4 - uTime * uSpeed + uPhase + 0.5);
        float pulse2 = exp(-pow((wavePos2 - 0.5) * 9.0, 2.0)) * 0.7;
        float ends = smoothstep(0.0, 0.08, vUv.x) * smoothstep(1.0, 0.90, vUv.x);
        float glow = max(pulse, pulse2);
        vec3 col = mix(uColor, uCoreCol, clamp(glow * 1.15, 0.0, 1.0));
        float a = (0.14 + 0.95 * glow) * ends * uOpacity;
        gl_FragColor = vec4(col * (0.85 + 1.1 * glow), a);
      }
    `,
  });
  return { mesh: new THREE.Mesh(geo, mat), mat };
}

export function camRig(cam, {
  yaw = 0, pitch = 0, dist = 2.65, tx = 0, ty = 0, tz = 0.08,
  t = 0, sway = 0.012, trauma = 0,
} = {}) {
  // Handheld weighted drift + squared trauma impulse shake
  const sh = trauma * trauma;
  const shakeX = sh * (Math.sin(t * 47.0) * 0.022 + Math.cos(t * 73.0) * 0.012);
  const shakeY = sh * (Math.cos(t * 53.0) * 0.022 + Math.sin(t * 67.0) * 0.012);
  const ay = yaw + Math.sin(t * 1.15) * sway;
  const ap = pitch + Math.cos(t * 0.85) * sway * 0.65;

  cam.position.set(
    tx + Math.sin(ay) * Math.cos(ap) * dist + shakeX,
    ty + Math.sin(ap) * dist + shakeY,
    tz + Math.cos(ay) * Math.cos(ap) * dist,
  );
  cam.lookAt(tx + shakeX * 0.4, ty + shakeY * 0.4, tz);
  cam.rotation.z += sh * Math.sin(t * 61.0) * 0.025;
}

export function buildDepth3DStage(E) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#030814');

  const PLANE_W = 1.08, PLANE_H = 1.92;
  const emptyCol = makeSolidTex('#030814', true);
  const emptyDepth = makeSolidTex('#808080', false);
  const blankMask = makeSolidTex('#FFFFFF', false);

  // 1. Recessed 3D Background Plane (used when a split _bg exists so fg floats in real space)
  const bgGeo = new THREE.PlaneGeometry(PLANE_W, PLANE_H, 48, 84);
  const bgMat = new THREE.ShaderMaterial({
    uniforms: {
      uCol: { value: emptyCol },
      uTime: { value: 0 },
      uDim: { value: 0.92 },
    },
    vertexShader: `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        vec3 p = position;
        // Subtle concave room curvature so background wraps naturally behind foreground
        p.z += (uv.x - 0.5) * (uv.x - 0.5) * 0.35 + (uv.y - 0.5) * (uv.y - 0.5) * 0.16;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }
    `,
    fragmentShader: `
      uniform sampler2D uCol;
      uniform float uDim;
      varying vec2 vUv;
      void main() {
        vec4 c = texture2D(uCol, vUv);
        gl_FragColor = vec4(c.rgb * uDim, 1.0);
      }
    `,
  });
  const bgMesh = new THREE.Mesh(bgGeo, bgMat);
  bgMesh.position.z = -0.22;
  bgMesh.scale.setScalar(1.22);
  bgMesh.visible = false;
  scene.add(bgMesh);

  // 2. High-Resolution Displaced Foreground 3D Mesh with Normals + Rim + Subsurface + Breath
  const fgGeo = new THREE.PlaneGeometry(PLANE_W, PLANE_H, 192, 340);
  const fgMat = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: true,
    uniforms: {
      uCol: { value: emptyCol },
      uDepth: { value: emptyDepth },
      uDepthScale: { value: 0.38 },
      uPulse: { value: 0.0 },
      uBreath: { value: 0.0 },
      uHotUv: { value: new THREE.Vector2(0.5, 0.5) },
      uHotRadius: { value: 0.16 },
      uHotColor: { value: new THREE.Color('#FF2A3E') },
      uRimColor: { value: new THREE.Color('#60A5FA') },
      uRimStrength: { value: 0.42 },
      uLightDir: { value: new THREE.Vector3(0.55, 0.65, 0.75) },
      uCalmBlend: { value: 0.0 },
      uCalmColor: { value: new THREE.Color('#38BDF8') },
      uUseAlpha: { value: 0.0 },
      uTime: { value: 0.0 },
    },
    vertexShader: `
      uniform sampler2D uDepth;
      uniform float uDepthScale;
      uniform float uPulse;
      uniform float uBreath;
      uniform vec2 uHotUv;
      uniform float uHotRadius;
      varying vec2 vUv;
      varying float vD;
      varying vec3 vViewPos;

      void main() {
        vUv = uv;
        float d = texture2D(uDepth, uv).r;
        vD = d;
        vec3 pos = position;

        // Micro physical chest/organ breath + localized hotspot throbbing
        vec2 duv = uv - uHotUv;
        duv.y *= 1.7778;
        float hDist = length(duv);
        float hMask = exp(-(hDist * hDist) / max(0.003, uHotRadius * uHotRadius));
        float breathLift = uBreath * smoothstep(0.35, 0.9, d) * 0.025;
        float pulseLift = hMask * uPulse * 0.032;

        pos.z += (d - 0.35) * uDepthScale + breathLift + pulseLift;
        vec4 mvPos = modelViewMatrix * vec4(pos, 1.0);
        vViewPos = -mvPos.xyz;
        gl_Position = projectionMatrix * mvPos;
      }
    `,
    fragmentShader: `
      uniform sampler2D uCol;
      uniform sampler2D uDepth;
      uniform float uDepthScale;
      uniform float uPulse;
      uniform vec2 uHotUv;
      uniform float uHotRadius;
      uniform vec3 uHotColor;
      uniform vec3 uRimColor;
      uniform float uRimStrength;
      uniform vec3 uLightDir;
      uniform float uCalmBlend;
      uniform vec3 uCalmColor;
      uniform float uUseAlpha;
      uniform float uTime;
      varying vec2 vUv;
      varying float vD;
      varying vec3 vViewPos;

      void main() {
        vec4 c = texture2D(uCol, vUv);
        if (uUseAlpha > 0.5 && c.a < 0.25) discard;

        // Reconstruct true 3D surface normal from smoothed depth gradient
        float e = 0.0042;
        float dL = texture2D(uDepth, vUv - vec2(e, 0.0)).r;
        float dR = texture2D(uDepth, vUv + vec2(e, 0.0)).r;
        float dD = texture2D(uDepth, vUv - vec2(0.0, e)).r;
        float dU = texture2D(uDepth, vUv + vec2(0.0, e)).r;
        float slope = uDepthScale * 5.2;
        vec3 N = normalize(vec3((dL - dR) * slope, (dD - dU) * slope, 1.0));
        vec3 V = normalize(vViewPos);
        vec3 L = normalize(uLightDir);
        vec3 H = normalize(L + V);

        // Cinema PBR shading: subtle dynamic Key Specular + Fresnel Rim Light
        float ndotl = max(dot(N, L), 0.0);
        float spec = pow(max(dot(N, H), 0.0), 22.0) * (0.14 + 0.16 * vD);
        float fresnel = pow(1.0 - clamp(dot(N, V), 0.0, 1.0), 2.7);
        float keyAccent = 0.90 + 0.16 * ndotl;

        // Hotspot glow + Subsurface warm crimson/calm shift
        vec2 duv = vUv - uHotUv;
        duv.y *= 1.7778;
        float dist = length(duv);
        float glow = exp(-(dist * dist) / max(0.002, uHotRadius * uHotRadius));

        // Cool red glow localized strictly near hotspot so Hero warm skin tones stay natural
        float redMask = clamp((c.r - max(c.g, c.b) * 1.18) * 3.0, 0.0, 1.0) * clamp(glow * 2.2, 0.0, 1.0);
        vec3 baseCol = mix(c.rgb * keyAccent, uCalmColor * (0.45 + 0.65 * glow + 0.18 * uPulse), redMask * uCalmBlend);

        vec3 tint = mix(uHotColor, uCalmColor, uCalmBlend);
        vec3 rimTint = mix(uRimColor, uCalmColor, uCalmBlend * 0.8);
        vec3 finalCol = baseCol
          + tint * glow * (0.26 + 0.44 * uPulse)
          + rimTint * fresnel * uRimStrength * (0.35 + 0.65 * vD)
          + vec3(1.0, 0.98, 0.94) * spec;

        float outA = uUseAlpha > 0.5 ? smoothstep(0.25, 0.72, c.a) : 1.0;
        gl_FragColor = vec4(finalCol, outA);
      }
    `,
  });
  const mesh = new THREE.Mesh(fgGeo, fgMat);
  mesh.scale.setScalar(1.16); // Generous overscan allows wide 3D camera orbits safely
  scene.add(mesh);

  // 3. Soft Circular Bokeh 3D Synaptic Dust Particles (zero square artifacts!)
  const glowSprite = makeGlowSpriteTex();
  const N = 130;
  const pPos = new Float32Array(N * 3);
  const pSeeds = [];
  for (let i = 0; i < N; i++) {
    pPos[i * 3] = (Math.random() - 0.5) * 1.5;
    pPos[i * 3 + 1] = (Math.random() - 0.5) * 2.2;
    pPos[i * 3 + 2] = 0.10 + Math.random() * 0.65;
    pSeeds.push([pPos[i * 3], pPos[i * 3 + 1], pPos[i * 3 + 2], 0.35 + Math.random() * 1.1]);
  }
  const pGeo = new THREE.BufferGeometry();
  pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
  const pMat = new THREE.PointsMaterial({
    color: '#60A5FA',
    map: glowSprite,
    size: 0.036,
    transparent: true,
    opacity: 0.65,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  });
  const pts = new THREE.Points(pGeo, pMat);
  scene.add(pts);

  // 4. Travelling 3D Neural Spline Tracts (mode-switched per anatomical narrative beat)
  const tractSets = {
    chest_up: [
      buildTractMesh([[-0.03, -0.32, 0.35], [-0.07, -0.10, 0.38], [-0.04, 0.14, 0.36], [0.02, 0.38, 0.33]], 0.0055),
      buildTractMesh([[0.04, -0.28, 0.34], [0.09, -0.04, 0.37], [0.03, 0.22, 0.35], [-0.01, 0.42, 0.32]], 0.0050),
    ],
    burn_acc: [
      buildTractMesh([[-0.06, -0.78, 0.31], [0.04, -0.45, 0.34], [0.06, -0.12, 0.36], [-0.02, 0.24, 0.38]], 0.0068),
      buildTractMesh([[0.06, -0.76, 0.30], [0.12, -0.36, 0.33], [0.04, -0.02, 0.36], [-0.04, 0.25, 0.38]], 0.0060),
      buildTractMesh([[-0.01, -0.68, 0.32], [-0.04, -0.25, 0.35], [0.01, 0.06, 0.37], [-0.05, 0.26, 0.39]], 0.0052),
    ],
    phone_spark: [
      buildTractMesh([[-0.22, -0.04, 0.36], [-0.07, 0.02, 0.41], [0.06, 0.08, 0.40], [0.17, 0.11, 0.36]], 0.0072),
      buildTractMesh([[-0.20, -0.01, 0.35], [-0.06, 0.09, 0.39], [0.08, 0.14, 0.38], [0.18, 0.12, 0.36]], 0.0058),
      buildTractMesh([[-0.21, -0.06, 0.35], [-0.04, -0.03, 0.40], [0.09, 0.04, 0.38], [0.16, 0.09, 0.35]], 0.0052),
    ],
    brain_down: [
      buildTractMesh([[0.01, 0.56, 0.32], [-0.03, 0.32, 0.36], [-0.05, 0.14, 0.38], [-0.03, -0.10, 0.36]], 0.0068),
      buildTractMesh([[0.03, 0.56, 0.31], [0.08, 0.28, 0.35], [0.04, -0.05, 0.37], [0.02, -0.34, 0.36]], 0.0062),
      buildTractMesh([[-0.03, 0.54, 0.31], [-0.14, 0.18, 0.35], [-0.16, -0.14, 0.36], [0.02, -0.30, 0.35]], 0.0052),
    ],
    calm_flow: [
      buildTractMesh([[0.02, -0.34, 0.33], [-0.02, -0.05, 0.36], [-0.05, 0.22, 0.38], [-0.14, 0.32, 0.35]], 0.0042),
      buildTractMesh([[0.04, -0.32, 0.33], [0.05, -0.02, 0.36], [0.00, 0.24, 0.38], [0.16, 0.30, 0.35]], 0.0042),
    ],
  };
  const allTracts = [];
  Object.values(tractSets).forEach((arr) => arr.forEach((tr) => {
    tr.mesh.visible = false;
    scene.add(tr.mesh);
    allTracts.push(tr);
  }));

  // 5. Dynamic 3D Energy Shockwave Ring
  const ringGeo = new THREE.RingGeometry(0.055, 0.070, 56);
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
    const t = new THREE.CanvasTexture(img);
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
    bgMesh,
    ring,
    set(colImg, depthImg, {
      bgImg = null,
      t = 0,
      depthScale = 0.38,
      pulse = 0.0,
      breath = 0.0,
      hotUv = [0.5, 0.52],
      hotRadius = 0.16,
      hotColor = '#FF2A3E',
      rimColor = '#60A5FA',
      rimStrength = 0.42,
      lightDir = [0.55, 0.65, 0.75],
      calmBlend = 0.0,
      particleCol = '#60A5FA',
      particleOpacity = 0.55,
      ringExpand = 0.0,
      tract = null,
      tractOpacity = 0.85,
      tractSpeed = 1.4,
      tractCol = '#FF3B4E',
      bgDim = 0.92,
    } = {}) {
      const ct = toTex(colImg, true), dt = toTex(depthImg, false), bt = bgImg ? toTex(bgImg, true) : null;
      if (ct) fgMat.uniforms.uCol.value = ct;
      if (dt) fgMat.uniforms.uDepth.value = dt;

      if (bt) {
        bgMesh.visible = true;
        bgMat.uniforms.uCol.value = bt;
        bgMat.uniforms.uDim.value = bgDim;
        bgMat.uniforms.uTime.value = t;
        fgMat.uniforms.uUseAlpha.value = 1.0;
        mesh.scale.setScalar(1.06);
      } else {
        bgMesh.visible = false;
        fgMat.uniforms.uUseAlpha.value = 0.0;
        mesh.scale.setScalar(1.18);
      }

      fgMat.uniforms.uDepthScale.value = depthScale;
      fgMat.uniforms.uPulse.value = pulse;
      fgMat.uniforms.uBreath.value = breath;
      fgMat.uniforms.uHotUv.value.set(hotUv[0], hotUv[1]);
      fgMat.uniforms.uHotRadius.value = hotRadius;
      fgMat.uniforms.uHotColor.value.set(hotColor);
      fgMat.uniforms.uRimColor.value.set(rimColor);
      fgMat.uniforms.uRimStrength.value = rimStrength;
      fgMat.uniforms.uLightDir.value.set(lightDir[0], lightDir[1], lightDir[2]);
      fgMat.uniforms.uCalmBlend.value = calmBlend;
      fgMat.uniforms.uTime.value = t;

      pMat.color.set(particleCol);
      pMat.opacity = particleOpacity;
      const arr = pGeo.attributes.position.array;
      for (let i = 0; i < N; i++) {
        const [bx, by, bz, sp] = pSeeds[i];
        arr[i * 3] = bx + Math.sin(t * sp + i) * 0.045;
        arr[i * 3 + 1] = by + Math.cos(t * 0.72 * sp + i) * 0.055;
        arr[i * 3 + 2] = bz;
      }
      pGeo.attributes.position.needsUpdate = true;

      for (const tr of allTracts) tr.mesh.visible = false;
      if (tract && tractSets[tract] && tractOpacity > 0.01) {
        tractSets[tract].forEach((tr, idx) => {
          tr.mesh.visible = true;
          tr.mat.uniforms.uTime.value = t;
          tr.mat.uniforms.uSpeed.value = tractSpeed;
          tr.mat.uniforms.uPhase.value = idx * 0.33;
          tr.mat.uniforms.uColor.value.set(tractCol);
          tr.mat.uniforms.uOpacity.value = tractOpacity;
        });
      }

      if (ringExpand > 0.01) {
        ring.visible = true;
        ring.position.set((hotUv[0] - 0.5) * PLANE_W, (hotUv[1] - 0.5) * PLANE_H, 0.28);
        ring.scale.setScalar(0.6 + ringExpand * 2.9);
        ringMat.opacity = (1.0 - ringExpand) * 0.65;
        ringMat.color.set(hotColor).lerp(new THREE.Color('#38BDF8'), calmBlend);
      } else {
        ring.visible = false;
      }
    },
  };
}
