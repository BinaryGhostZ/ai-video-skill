"""The shared sound-effects library: ~/.faceless-shorts/sfx/ + catalog.json. Every video draws from it; it grows.

  scripts/py scripts/sfx_lib.py add <file> --type whoosh --id whoosh-air-soft --source "Pixabay" --license "Pixabay"
  scripts/py scripts/sfx_lib.py scan        register loose files already in the folder (whoosh.wav -> type whoosh)
  scripts/py scripts/sfx_lib.py list [--type pop]

Each clip is trimmed of silence and level-matched (-20 dB RMS, peak -1.5 dB) on the way in, so one level per cue
type works for every clip. Name ids by what the sound IS (pop-soft-wood, riser-short-airy), not by the video, so the
next video can reuse it. --type is the cue type the shots use (whoosh slide pop plop gulp boing bubbles sizzle
sparkle thud slam tock zip alarm bell riser boom inhale ding heartbeat); several clips per type rotate.
Only add sounds you may use commercially; keep --source and --license honest.
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
LIB = HOME / 'sfx'
CAT = LIB / 'catalog.json'
EXTS = ('.wav', '.mp3', '.ogg', '.flac')


def load():
    return json.loads(CAT.read_text(encoding='utf-8')) if CAT.exists() else {'clips': []}


def save(c):
    LIB.mkdir(parents=True, exist_ok=True)
    c['clips'].sort(key=lambda e: (e['type'], e['id']))
    CAT.write_text(json.dumps(c, indent=1, ensure_ascii=False), encoding='utf-8')


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                         capture_output=True, text=True).stdout.strip()
    return round(float(out or 0), 3)


def normalize(src, dst):
    """trim silence, set the loudness to -20 dB RMS over the sound itself, peak capped at -1.5 dB.
    Short clicks hit the peak cap first and stay quieter: raise their "gain_db" in the plan (the mix report shows it)."""
    import numpy as np
    from scipy.io import wavfile
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(src), '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    if not len(x) or np.abs(x).max() < 1e-6:
        sys.exit(f'{src}: silent or unreadable')
    on = np.where(np.abs(x) > np.abs(x).max() * 10 ** (-50 / 20))[0]
    x = x[max(0, on[0] - 240):on[-1] + 480]
    act = x[np.abs(x) > np.abs(x).max() * 0.01]
    gain = 10 ** (-20 / 20) / (np.sqrt(np.mean(act ** 2)) + 1e-9)
    gain = min(gain, 10 ** (-1.5 / 20) / np.abs(x).max())
    x = x * gain
    wavfile.write(dst, 48000, (np.clip(x, -1, 1) * 32767).astype(np.int16))
    return round(20 * np.log10(np.sqrt(np.mean(x[np.abs(x) > np.abs(x).max() * 0.01] ** 2)) + 1e-9), 1)


def add(c, src, typ, sid, source, lic, tags):
    src = Path(src)
    sid = sid or re.sub(r'[^a-z0-9-]+', '-', src.stem.lower()).strip('-')
    if any(e['id'] == sid for e in c['clips']):
        sys.exit(f'id "{sid}" already exists: pick another --id')
    dst = LIB / f'{sid}.wav'
    LIB.mkdir(parents=True, exist_ok=True)
    level = normalize(src, dst)
    e = {'id': sid, 'file': dst.name, 'type': typ, 'tags': tags, 'duration_s': probe(dst), 'rms_db': level,
         'source': source or 'unknown', 'license': lic or 'unknown', 'used_in': []}
    c['clips'].append(e)
    print(f'+ {sid} ({typ}, {e["duration_s"]} s, {level} dB RMS)')


def main():
    ap = argparse.ArgumentParser(description='Shared SFX library (see the top of this file)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a1 = sub.add_parser('add'); a1.add_argument('file'); a1.add_argument('--type', required=True)
    a1.add_argument('--id'); a1.add_argument('--source'); a1.add_argument('--license'); a1.add_argument('--tags', default='')
    sub.add_parser('scan')
    a3 = sub.add_parser('list'); a3.add_argument('--type')
    a = ap.parse_args()
    c = load()
    if a.cmd == 'add':
        add(c, a.file, a.type, a.id, a.source, a.license, [t for t in a.tags.split(',') if t])
        save(c)
    elif a.cmd == 'scan':
        known = {e['file'] for e in c['clips']}
        loose = [p for p in sorted(LIB.glob('*')) if p.suffix.lower() in EXTS and p.name not in known]
        for p in loose:              # whoosh.wav / whoosh_2.mp3 -> type "whoosh"
            typ = re.split(r'[_\-\s\d]', p.stem.lower())[0]
            add(c, p, typ, f'{p.stem.lower()}-n', 'unknown (scan)', 'unknown', [])
        save(c)
        print(f'{len(loose)} loose file(s) registered. Fill in source/license in {CAT}.')
    else:
        for e in c['clips']:
            if not a.type or e['type'] == a.type:
                print(f'{e["type"]:9} {e["id"]:28} {e["duration_s"]:5.2f}s {e.get("rms_db")} dB  {e["license"]}  used in: {len(e["used_in"])}')
        print(f'{len(c["clips"])} clips in {LIB}')


if __name__ == '__main__':
    main()
