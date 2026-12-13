// Kinetic RTL/LTR Captions: word-synced pop + active spoken word bounce + yellow highlight.
import { ctx, C, lerp, seg, eob, eo } from './lib.js';
import { T, lineWords } from './timing.js';

export const CAP = { y: 1445, size: 112, maxW: 920 };
let caps = [];
const hasArabic = (s) => /[\u0600-\u06FF]/.test(String(s));
const nm = (w) => String(w).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');

function autoChunks(text) {
  const rtl = hasArabic(text);
  const ws = (rtl ? text : text.toUpperCase()).split(/\s+/).filter(Boolean), out = [];
  for (let i = 0; i < ws.length;) { const n = ws.length - i === 4 ? 2 : Math.min(3, ws.length - i); out.push(ws.slice(i, i + n)); i += n; }
  return out.map((c) => { const k = c.reduce((b, w, j) => (nm(w).length > nm(c[b]).length ? j : b), 0); return c.map((w, j) => (j === k ? '*' + w : w)).join(' '); });
}

export function buildCaptions(script) {
  caps = [];
  script.lines.forEach((ln, i) => {
    const chunks = (ln.caps ? ln.caps.split('|') : autoChunks(ln.text)).map((s) => s.trim()).filter(Boolean);
    const ws = lineWords(i); if (!ws.length) return;
    const counts = chunks.map((c) => c.split(/\s+/).length), N = counts.reduce((a, b) => a + b, 0);
    let acc = 0, from = 0;
    chunks.forEach((c, j) => {
      const first = nm(c.split(/\s+/)[0]);
      let idx = j === 0 ? 0 : ws.findIndex((w, k) => k > from && first && (nm(w.w) === first || (first.length > 2 && nm(w.w).startsWith(first))));
      if (idx < 0) idx = Math.max(from + (j ? 1 : 0), Math.min(ws.length - 1, Math.round(acc * ws.length / N)));
      const endIdx = j === chunks.length - 1 ? ws.length : Math.min(ws.length, idx + counts[j]);
      const chunkWords = c.split(/\s+/).map((w, wi) => {
        const refW = ws[Math.min(ws.length - 1, idx + wi)] || ws[idx];
        return { txt: w.replace('*', ''), hi: w.startsWith('*'), s: refW.s, e: refW.e };
      });
      acc += counts[j]; from = idx;
      caps.push({ line: i, rtl: hasArabic(c), s: ws[idx].s - 0.05, words: chunkWords, endIdx });
    });
  });
  caps.forEach((c, k) => {
    const next = caps[k + 1], lineEnd = T.lines[c.line].end;
    c.e = next ? (next.s - lineEnd > 0.7 && next.line !== c.line ? lineEnd + 0.35 : next.s) : T.dur;
  });
  return caps;
}
export const captionList = () => caps;

export function drawCaption(t) {
  const c = caps.find((c) => t >= c.s && t < c.e); if (!c) return;
  const lt = t - c.s, rtl = !!c.rtl, size = rtl ? CAP.size : 146;
  ctx.font = `${rtl ? 700 : 900} ${size}px ${rtl ? 'Cairo, "Segoe UI", Tahoma, Arial, sans-serif' : 'Inter'}`;
  ctx.letterSpacing = rtl ? '0px' : '-2px';
  const sp = size * (rtl ? 0.34 : 0.26);
  c.words.forEach((w) => (w.w = ctx.measureText(w.txt).width));
  const width = (ws) => ws.reduce((a, w) => a + w.w, 0) + sp * (ws.length - 1);
  let lines = [c.words];
  if (width(c.words) > CAP.maxW && c.words.length > 1) {
    let best = null;
    for (let i = 1; i < c.words.length; i++) { const a = c.words.slice(0, i), b = c.words.slice(i), m = Math.max(width(a), width(b)); if (!best || m < best.m) best = { m, l: [a, b] }; }
    lines = best.l;
  }
  const fit = Math.min(1, CAP.maxW / Math.max(...lines.map(width)));
  const sc = (lt < 0.18 ? lerp(0.68, 1, eob(seg(lt, 0, 0.18))) : 1) * fit;
  ctx.save(); ctx.translate(540, CAP.y); ctx.scale(sc, sc);
  ctx.direction = rtl ? 'rtl' : 'ltr';
  ctx.textBaseline = 'middle'; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
  const lh = size * 1.18, y0 = -(lines.length - 1) * lh / 2;
  lines.forEach((ln, li) => {
    const vis = rtl ? ln.slice().reverse() : ln;
    let x = -width(vis) / 2; const y = y0 + li * lh;
    for (const w of vis) {
      const active = t >= w.s - 0.03 && t <= w.e + 0.06;
      const pulse = active ? 1 + 0.11 * eo(seg(t, w.s - 0.03, w.s + 0.09)) : 1;
      const cx = x + w.w / 2;
      ctx.save(); ctx.translate(cx, y - (active ? 6 : 0)); ctx.scale(pulse, pulse);
      ctx.shadowColor = 'rgba(8, 12, 20, 0.72)'; ctx.shadowBlur = rtl ? 14 : 10; ctx.shadowOffsetY = 5;
      ctx.lineWidth = rtl ? 13 : 24; ctx.strokeStyle = 'rgba(12, 16, 24, 0.92)';
      ctx.strokeText(w.txt, -w.w / 2, 0);
      ctx.shadowColor = 'transparent';
      ctx.fillStyle = w.hi ? C.yellow : C.white;
      ctx.fillText(w.txt, -w.w / 2, 0);
      ctx.restore();
      x += w.w + sp;
    }
  });
  ctx.direction = 'ltr'; ctx.letterSpacing = '0px'; ctx.restore();
}
