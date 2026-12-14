"""The per-video sound plan: every effect, the word it lands on, and the sound it will use. The USER approves it
before the mix (it is their ear), then tools/mix.py follows it.

  scripts/py scripts/sfx_plan.py <project>          data/cues.json (from the shots) -> data/sfx_plan.json + table
  scripts/py scripts/sfx_plan.py <project> --show   print the current plan again

Change a cue in data/sfx_plan.json: "off": true (drop it) · "gain_db": 3 (louder) · "sfx": "<library id>" or
"procedural" (pick the sound) · "t" (move it, e.g. into a pause). Then: python tools/mix.py, and read the
audibility table it prints (a cue under +1 dB is not heard over the voice).
After the video is done, the clips it used are recorded in the library catalog ("used_in").
"""
import argparse, json, sys
from pathlib import Path


def table(plan):
    print(f'{"#":>3} {"time":>6} {"type":9} {"sound":28} {"gain":>5}  word under it')
    for k, c in enumerate(plan['cues']):
        off = '  OFF' if c.get('off') else ''
        print(f'{k:3d} {c["t"]:6.2f} {c["type"]:9} {c.get("sfx", "?")[:28]:28} {c.get("gain_db", 0):+5.1f}  '
              f'{c.get("word", "")}{off}')


def main():
    ap = argparse.ArgumentParser(description='Per-video SFX plan (see the top of this file)')
    ap.add_argument('project')
    ap.add_argument('--show', action='store_true')
    a = ap.parse_args()
    P = Path(a.project).resolve()
    pp = P / 'data/sfx_plan.json'
    if a.show:
        return table(json.loads(pp.read_text(encoding='utf-8')))
    sys.path.insert(0, str(P / 'tools'))
    try:
        import sfxlib
    except ImportError:
        sys.exit(f'{P}/tools/sfxlib.py missing: this style has no SFX library support yet (deep-dive, arabic-motion do)')
    cues = json.loads((P / 'data/cues.json').read_text(encoding='utf-8'))['cues']
    wj = P / 'data/words.json'
    words = json.loads(wj.read_text(encoding='utf-8')) if wj.exists() else []
    cat = sfxlib.catalog()
    old = {(round(c['t'], 2), c['type']): c for c in json.loads(pp.read_text(encoding='utf-8'))['cues']} if pp.exists() else {}
    out = []
    for k, c in enumerate(cues):
        prev = old.get((round(c['t'], 2), c['type']), {})
        c = {**c, **{x: prev[x] for x in ('off', 'gain_db', 'sfx') if x in prev}}   # keep the user's earlier edits
        if 'sfx' not in c:
            c['sfx'] = sfxlib.resolve(P, c, k, cat)[1]
        near = [w for w in words if w.get('s', 0) <= c['t'] + 0.15 and w.get('e', 0) >= c['t'] - 0.15]
        c['word'] = near[0]['w'] if near else '(pause)'
        out.append(c)
    plan = {'note': 'Edit off / gain_db / sfx / t, then python tools/mix.py. The user approves this before the mix.',
            'cues': out}
    pp.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding='utf-8')
    table(plan)
    lib_ids = {e['id'] for e in cat}
    used = sorted({c['sfx'] for c in out if c['sfx'] in lib_ids and not c.get('off')})
    if used:
        cp = sfxlib.LIB / 'catalog.json'
        catj = json.loads(cp.read_text(encoding='utf-8'))
        for e in catj['clips']:
            if e['id'] in used and P.name not in e['used_in']:
                e['used_in'].append(P.name)
        cp.write_text(json.dumps(catj, indent=1, ensure_ascii=False), encoding='utf-8')
    n_proc = sum(1 for c in out if c['sfx'] == 'procedural')
    print(f'\n-> {pp}  ({len(out)} cues; {n_proc} procedural, {len(out) - n_proc} from files)')
    print('USER: approve or change this list before mixing (turn cues off, louder, another sound).')


if __name__ == '__main__':
    main()
