"""Same lines, different Egyptian voice engines, one file to listen to: decides which engine the channel uses.

  scripts/py scripts/voice_ab.py <project> --lines 1,2,3,6,8,9,14
  scripts/py scripts/voice_ab.py <project> --lines 1,2 --voices eg-chatterbox,voicetut:Karim,voicetut:Tareq

Writes <project>/review/ab/all.wav (engine 1, beep, engine 2, beep ...) and index.md with the order. Nothing in the
project changes: each engine runs voice.py --spot-check on a copy of script.json in review/ab/<engine>/.
VoiceTut gets the raw text (it has its own Egyptian normalizer); Chatterbox gets the lexicon as usual.
"""
import argparse, json, re, shutil, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

SR = 24000


def main():
    ap = argparse.ArgumentParser(description='A/B the Egyptian voice engines on the same lines')
    ap.add_argument('project')
    ap.add_argument('--lines', required=True, help='line indices, e.g. 1,2,3')
    ap.add_argument('--voices', default='eg-chatterbox,voicetut:Karim,voicetut:Tareq')
    a = ap.parse_args()
    P = Path(a.project).resolve()
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    out = P / 'review' / 'ab'
    out.mkdir(parents=True, exist_ok=True)
    beep = 0.25 * np.sin(2 * np.pi * 880 * np.arange(int(0.15 * SR)) / SR)
    gap = np.zeros(int(0.6 * SR))
    audio, idx, t = [], [f'# Same lines ({a.lines}), different engines\n', '| # | engine | at (s) |', '|---|---|---|'], 0.0
    for n, v in enumerate([x.strip() for x in a.voices.split(',') if x.strip()], 1):
        d = out / re.sub(r'[^\w-]+', '_', v)
        (d / 'review').mkdir(parents=True, exist_ok=True)
        s2 = dict(S, voice=v)
        if v.startswith('voicetut'):
            s2['normalize_phonetics'] = False
            s2['lines'] = [{k: val for k, val in ln.items() if k != 'tts'} for ln in S['lines']]
        (d / 'script.json').write_text(json.dumps(s2, ensure_ascii=False, indent=1), encoding='utf-8')
        for f in ('pronunciation_lexicon.json', 'phonetics.json'):
            if (P / f).exists():
                shutil.copy(P / f, d / f)
        if (P / 'voices').exists() and not (d / 'voices').exists():
            shutil.copytree(P / 'voices', d / 'voices')
        print(f'== {n}. {v}', flush=True)
        r = subprocess.run([sys.executable, str(Path(__file__).with_name('voice.py')), str(d), '--spot-check', a.lines])
        wp = d / 'review' / 'spot_check.wav'
        if r.returncode or not wp.exists():
            print(f'[SKIP] {v}: no audio (see the error above)')
            continue
        sr, x = wavfile.read(wp)
        x = x.astype(np.float64) / 32767.0
        if x.ndim > 1:
            x = x.mean(axis=1)
        if sr != SR:
            from scipy.signal import resample_poly
            x = resample_poly(x, SR, sr)
        idx.append(f'| {n} | {v} | {t:.1f} |')
        audio += [x, gap, beep, gap]
        t += (len(x) + 2 * len(gap) + len(beep)) / SR
    if not audio:
        raise SystemExit('No engine produced audio.')
    wavfile.write(out / 'all.wav', SR, (np.clip(np.concatenate(audio), -1, 1) * 32767).astype(np.int16))
    idx.append('\nPick the engine that says the hard words right; set it as "voice" in script.json '
               '(and in assets/channel.json "defaults.voice" for every video).')
    (out / 'index.md').write_text('\n'.join(idx) + '\n', encoding='utf-8')
    print(f'\nListen: {out / "all.wav"}\nOrder:  {out / "index.md"}')


if __name__ == '__main__':
    main()
