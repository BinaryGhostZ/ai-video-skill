"""Sound effects for tools/mix.py: which sound each cue uses, and whether it can actually be heard.

Sources, first match wins:
  cue "sfx": "<id>"                 a library clip by id (or <project>/sfx/<id>.wav)
  <project>/sfx/<type>.wav          a project-only file for that cue type
  library clips of that type        ~/.faceless-shorts/sfx/ (scripts/sfx_lib.py add); variants rotate per cue
  ~/.faceless-shorts/sfx/<type>.wav loose legacy files
  procedural                        the numpy sound in mix.py
The cue list is data/sfx_plan.json when it exists (scripts/sfx_plan.py: the per-video plan the USER approves; set
"off": true or "gain_db" there), else data/cues.json from the shots.
"""
import json, os, subprocess
from pathlib import Path
import numpy as np

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
LIB = HOME / 'sfx'
EXTS = ('.wav', '.mp3', '.ogg', '.flac')


def read(path, sr):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-f', 'f32le', '-ac', '1', '-ar', str(sr), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def catalog():
    p = LIB / 'catalog.json'
    return json.loads(p.read_text(encoding='utf-8')).get('clips', []) if p.exists() else []


def cues(P):
    plan, cj = P / 'data/sfx_plan.json', P / 'data/cues.json'
    if plan.exists():
        if cj.exists() and cj.stat().st_mtime > plan.stat().st_mtime + 1:
            print('[WARN] data/cues.json is newer than data/sfx_plan.json: re-run scripts/sfx_plan.py if shots changed')
        cs = json.loads(plan.read_text(encoding='utf-8'))['cues']
        print(f'sfx: data/sfx_plan.json ({sum(1 for c in cs if not c.get("off"))} of {len(cs)} cues on)')
        return [c for c in cs if not c.get('off')]
    return json.loads(cj.read_text(encoding='utf-8'))['cues']


def _first(paths):
    for p in paths:
        if p.exists():
            return p
    return None


def resolve(P, c, k, cat=None):
    """-> (path or None, id). k = cue index, so variants of one type alternate instead of repeating."""
    cat = catalog() if cat is None else cat
    sid = c.get('sfx')
    if sid and sid != 'procedural':
        hit = next((e for e in cat if e['id'] == sid), None)
        if hit:
            return LIB / hit['file'], sid
        p = _first(P / 'sfx' / f'{sid}{e}' for e in EXTS)
        if p:
            return p, sid
        print(f'[WARN] sfx "{sid}" not found, using the default for {c["type"]}')
    if sid == 'procedural':
        return None, 'procedural'
    p = _first(P / 'sfx' / f'{c["type"]}{e}' for e in EXTS)
    if p:
        return p, f'project:{c["type"]}'
    variants = [e for e in cat if e.get('type') == c['type']]
    if variants:
        e = variants[k % len(variants)]
        return LIB / e['file'], e['id']
    p = _first(LIB / f'{c["type"]}{e}' for e in EXTS)
    if p:
        return p, f'legacy:{c["type"]}'
    return None, 'procedural'


def report(with_fx, without_fx, placed, sr):
    """Each cue's loudest 50 ms against the voice + music under it (dB). Over 50 ms frames, not a long average, so a
    short slam or pop is judged at its hit. Below about -10 dB a cue is buried under the voice."""
    fx, f = with_fx - without_fx, int(0.05 * sr)
    lines, quiet = [], 0
    for t, typ, sid, d in placed:
        i, j = int(t * sr), int((t + max(0.1, min(d, 1.5))) * sr)
        best = -99.0
        for a in range(i, min(j, len(fx)) - f + 1, f // 2):
            e = np.sqrt(np.mean(fx[a:a + f] ** 2)) + 1e-9
            if e < 1e-5:
                continue
            best = max(best, 20 * np.log10(e / (np.sqrt(np.mean(without_fx[a:a + f] ** 2)) + 1e-6)))
        tag = 'NOT HEARD' if best < -10 else 'faint' if best < -4 else ''
        quiet += best < -10
        lines.append(f'  {t:6.2f}s {typ:9} {sid[:28]:28} {best:+6.1f} dB {tag}')
    print('sfx vs voice+music at each cue (loudest 50 ms; under -10 dB = buried):')
    print('\n'.join(lines))
    if quiet:
        print(f'[WARN] {quiet} cue(s) buried: raise "gain_db" in data/sfx_plan.json, move them into a pause, or turn them off')
