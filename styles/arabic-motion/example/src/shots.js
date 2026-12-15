// Arabic Motion Pro example: kinetic RTL captions, dynamic beatDrop, live meters & character motion.
import { ctx, C, clamp, lerp, seg, eo, eio, eob, fillAll, bigText } from './core/lib.js';
import { L, Wd } from './core/timing.js';
import * as K from './core/kit.js';

export function buildShots(assets) {
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {}) => CUES.push({ t: +t.toFixed(3), type, ...o });
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.08);

  {
    const st = cut(0), rew = Wd('مكافأة', 0) - st;
    add({ id: 'S01', at: st, cam: [540, 720], zoom: 0.08, note: 'dopamine meter fills up',
      draw(lt, d, t) {
        fillAll(C.bg);
        K.man({ x: 300, y: 800, s: 0.78, arm: K.ARM.present, eyes: 'n', mouth: 'grin', look: 0.8 });
        K.meterBar(640, 520, 480, 92, eo(seg(lt, 0.15, rew + 1.0)), 'دوبامين', C.cyan);
        K.sparkleStars(640, 520, 180, t, 0.75);
      } });
    cue(st + 0.1, 'tock'); cue(st + rew, 'pop');
  }

  {
    const st = cut(1), lazy = Wd('بالكسل', 1) - st;
    add({ id: 'S02', at: st, cam: [540, 720], zoom: 0.09, note: 'procrastination warning gets red X',
      draw(lt) {
        fillAll(C.bg);
        K.man({ x: 280, y: 810, s: 0.76, arm: K.ARM.scratch, eyes: 'wide', mouth: 'o', frown: 1 });
        K.pill('التأجيل', 670, 520, 56, C.shirt, C.white, eob(seg(lt, 0.05, 0.3)));
        if (lt > lazy) K.redX(670, 520, 0.45 * eob(seg(lt, lazy, lazy + 0.2)), 0.92);
      } });
    cue(st, 'whoosh'); cue(st + lazy, 'slam'); cue(Math.max(st, L(2) - 1.2), 'riser', { dur: 1.1 });
  }

  {
    const st = cut(2), start = Wd('وابدأ', 2) - st;
    add({ id: 'S03', at: st, cam: [540, 720], zoom: 0.1, note: 'action beatDrop with CTA',
      draw(lt, d, t) {
        fillAll(C.bg);
        K.man({ x: 540, y: 860, s: 0.76, arm: K.ARM.fist, armL: K.ARM.wave, eyes: 'n', mouth: 'grin' });
        K.ctaBadges(540, 395, 0.9, eob(seg(lt, start, start + 0.3)));
        K.sparkleStars(540, 395, 280, t, 0.95);
      } });
    cue(st, 'boom'); cue(st + start, 'sparkle', { dur: 1.0 });
  }

  return { shots: S, cues: CUES };
}
