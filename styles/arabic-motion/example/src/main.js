// Boot: fonts + optional script.assets images → timing → kinetic captions → shots.
import { W, H, C, setCtx, ctx, clamp, eo, eio } from './core/lib.js';
import { T, loadTiming } from './core/timing.js';
import { buildCaptions, drawCaption, captionList } from './core/captions.js';
import { buildShots } from './shots.js';

const cv = document.getElementById('cv');
setCtx(cv.getContext('2d'));
const OP = (window.OP = { ready: false, assets: {} });

function loadAsset(src) {
  if (/\.(mp4|webm)(\?|$)/i.test(src)) {
    return new Promise((res, rej) => {
      const v = document.createElement('video');
      v.muted = true; v.loop = true; v.playsInline = true; v.preload = 'auto';
      v.onloadeddata = () => res(v);
      v.onerror = () => rej(new Error(`failed to load ${src}`));
      v.src = src;
    });
  }
  return new Promise((res, rej) => {
    const img = new Image();
    img.onload = () => res(img);
    img.onerror = () => rej(new Error(`failed to load ${src}`));
    img.src = src;
  });
}

function drawBanner() {
  const b = OP.script?.banner;
  if (!b || !b.length) return;
  ctx.save();
  ctx.fillStyle = C.ink; ctx.fillRect(0, 0, W, 226);
  ctx.fillStyle = C.shirt; ctx.fillRect(0, 220, W, 6);
  ctx.direction = 'rtl'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.letterSpacing = '0px';
  ctx.font = '700 60px Cairo, "Segoe UI", Tahoma, Arial, sans-serif';
  ctx.fillStyle = C.yellow; ctx.fillText(b[0] || '', W / 2, 74, W - 80);
  if (b[1]) {
    ctx.font = '700 56px Cairo, "Segoe UI", Tahoma, Arial, sans-serif';
    ctx.fillStyle = C.white; ctx.fillText(b[1], W / 2, 154, W - 80);
  }
  ctx.direction = 'ltr';
  ctx.restore();
}

function draw(t) {
  t = clamp(t, 0, T.dur - 1e-4);
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.letterSpacing = '0px';
  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
  const S = OP._shots; let i = S.length - 1; while (i > 0 && S[i].at > t) i--;
  const sh = S[i], end = i < S.length - 1 ? S[i + 1].at : T.dur, d = end - sh.at, lt = t - sh.at;
  const punch = 1 + 0.10 * (1 - eo(clamp(lt / 0.28)));
  const drift = 1 + (sh.zoom ?? 0.07) * eio(clamp(lt / d));
  const [cx, cy] = sh.cam || [540, 760];
  ctx.save(); ctx.translate(cx, cy); ctx.scale(punch * drift, punch * drift); ctx.translate(-cx, -cy);
  sh.draw(lt, d, t);
  ctx.restore();
  ctx.globalAlpha = 1; ctx.letterSpacing = '0px';
  if (i > 0 && lt < 0.11) { ctx.fillStyle = '#FFFFFF'; ctx.globalAlpha = 0.5 * (1 - lt / 0.11); ctx.fillRect(0, 0, W, H); ctx.globalAlpha = 1; }
  drawBanner();
  const fade = clamp((T.dur - t) / 0.3);   // no fade-in: frame 0 is the feed preview and the hook, fully composed
  if (fade < 1) { ctx.fillStyle = '#000'; ctx.globalAlpha = 1 - fade; ctx.fillRect(0, 0, W, H); ctx.globalAlpha = 1; }
  drawCaption(t);
  if (OP.progress) {   // thin top bar: tells the viewer how short this is ("progressBar": false in script.json to hide)
    ctx.fillStyle = 'rgba(255,255,255,0.18)'; ctx.fillRect(0, 0, W, 7);
    ctx.fillStyle = OP.progress; ctx.fillRect(0, 0, W * (t / T.dur), 7);
  }
}

(async () => {
  try {
    await document.fonts.load('900 100px Inter'); await document.fonts.load('700 100px Cairo', 'بب'); await document.fonts.load('900 100px Cairo', 'بب');
    const script = await (await fetch('script.json', { cache: 'no-store' })).json();
    OP.progress = script.progressBar === false ? null : (script.progressColor || '#19A7A0');
    if (script.assets) {
      await Promise.all(Object.entries(script.assets).map(async ([k, p]) => { OP.assets[k] = await loadAsset(p); }));
    }
    await loadTiming();
    buildCaptions(script);
    const { shots, cues } = buildShots(OP.assets);
    shots.sort((a, b) => a.at - b.at);
    OP._shots = shots; OP.script = script;
    OP.duration = () => T.dur;
    OP.draw = draw;
    OP.frame = async (t, q = 0.92) => {
      const vids = Object.values(OP.assets).filter((v) => v && v.tagName === 'VIDEO');
      if (vids.length) {
        const S = OP._shots; let si = S.length - 1; while (si > 0 && S[si].at > t) si--;
        const lt = Math.max(0, t - S[si].at);
        await Promise.all(vids.map((v) => new Promise((res) => {
          const target = v.duration ? (lt % v.duration) : 0;
          if (Math.abs(v.currentTime - target) < 0.015) return res();
          v.onseeked = () => { v.onseeked = null; res(); };
          v.currentTime = target;
        })));
      }
      draw(t); return cv.toDataURL('image/jpeg', q);
    };
    OP.shots = () => shots.map((s, i) => ({ id: s.id, at: +s.at.toFixed(3), end: +(i < shots.length - 1 ? shots[i + 1].at : T.dur).toFixed(3), note: s.note || '' }));
    OP.captions = () => captionList().map((c) => ({ s: +c.s.toFixed(3), e: +c.e.toFixed(3), text: c.words.map((w) => (w.hi ? '*' : '') + w.txt).join(' ') }));
    OP.cues = () => cues.slice().sort((a, b) => a.t - b.t);
    OP.ready = true;
    const q = new URLSearchParams(location.search);
    if (!q.has('capture')) {
      if (q.has('t')) draw(+q.get('t'));
      else {
        const audio = new Audio('data/mix.wav'); let t0 = null;
        const btn = document.getElementById('play'); btn.hidden = false;
        btn.onclick = () => { btn.hidden = true; t0 = performance.now(); audio.currentTime = 0; audio.play().catch(() => {}); };
        const loop = (now) => { const t = t0 == null ? 0 : (now - t0) / 1000; draw(t0 == null ? 0 : t); if (t0 != null && t > T.dur) { t0 = null; btn.hidden = false; } requestAnimationFrame(loop); };
        requestAnimationFrame(loop);
      }
    }
  } catch (e) { OP.bootError = String(e && e.stack || e); console.error(e); }
})();
