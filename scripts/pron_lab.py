"""Pronunciation lab: hear several spellings of a hard word in its real sentence, pick the one that sounds right,
and save it to the lexicon so every future video says it that way. Runs in venv-eg (needs the Chatterbox model):

  PY=~/.faceless-shorts/venv-eg/Scripts/python.exe          (Linux/macOS: venv-eg/bin/python)
  $PY scripts/pron_lab.py <project> "قناة" "قَناة" "قنات" "ءناة"     try spellings (the 1st is the word as written)
  $PY scripts/pron_lab.py <project> "الكورتيزول"                    no spellings: as-is · current lexicon · no tashkeel
  $PY scripts/pron_lab.py <project> --pick "قناة=3"                 save take 3's spelling to <project>/pronunciation_lexicon.json
  $PY scripts/pron_lab.py <project> --pick "قناة=3" --global        ... to ~/.faceless-shorts/pronunciation_lexicon.json (all videos)

The sentence is the first script line containing the word (or --in "جملة فيها {}"). Each spelling is spoken with
--seeds seeds (default 3) so one lucky or unlucky seed doesn't decide. Output: review/pron_lab/<n>/all.wav
(spelling 1 seed 1, 2, 3, beep, spelling 2 ...) and index.md, which lists what you hear in order.
"""
import argparse, json, os, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from phonetics_ar import apply_lexicon, clean_for_tts, normalize_egyptian_tts, strip_harakat

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
SR = 24000


def pick(P, spec, global_):
    word, n = spec.rsplit('=', 1)
    labs = sorted((P / 'review' / 'pron_lab').glob('*/variants.json'), key=lambda p: p.stat().st_mtime, reverse=True)
    for vj in labs:
        v = json.loads(vj.read_text(encoding='utf-8'))
        if v['word'] == word:
            chosen = v['variants'][int(n) - 1]
            break
    else:
        raise SystemExit(f'No pron_lab run for "{word}" in {P / "review/pron_lab"}')
    lex_p = (HOME if global_ else P) / 'pronunciation_lexicon.json'
    lex = json.loads(lex_p.read_text(encoding='utf-8')) if lex_p.exists() else {}
    if chosen == word:
        lex.pop(word, None)
        print(f'"{word}" sounds right as written: removed any override from {lex_p}')
    else:
        lex[word] = chosen
        print(f'{lex_p}: "{word}" -> "{chosen}"')
    lex_p.parent.mkdir(parents=True, exist_ok=True)
    lex_p.write_text(json.dumps(lex, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description='Audition spellings of a hard word and save the winner')
    ap.add_argument('project')
    ap.add_argument('word', nargs='?')
    ap.add_argument('spellings', nargs='*')
    ap.add_argument('--in', dest='carrier', help='sentence with {} where the word goes (default: its script line)')
    ap.add_argument('--seeds', type=int, default=3)
    ap.add_argument('--pick', help='"word=N": save spelling N (as numbered in index.md)')
    ap.add_argument('--global', dest='global_', action='store_true', help='with --pick: save for every video')
    a = ap.parse_args()
    P = Path(a.project)
    if a.pick:
        return pick(P, a.pick, a.global_)
    if not a.word:
        ap.error('give a word to test, or --pick')
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    phon = S.get('phonetics') if isinstance(S.get('phonetics'), dict) else None
    if a.carrier:
        carrier = a.carrier if '{}' in a.carrier else a.carrier + ' {}'
    else:
        line = next((ln['text'] for ln in S['lines'] if a.word in ln['text']), None)
        if not line:
            raise SystemExit(f'"{a.word}" is not in any script line: pass --in "جملة فيها {{}}"')
        carrier = line.replace(a.word, '{}', 1)

    variants = [a.word] + a.spellings if a.spellings else \
        list(dict.fromkeys([a.word, apply_lexicon(a.word, phon, P), strip_harakat(a.word)]))
    if len(variants) < 2 and not a.spellings:
        print('(the lexicon has no entry for this word yet: add spellings to compare)')

    import torch
    from egyptian_tts import default_ref_audio, generate, load_model
    model, ref = load_model(), default_ref_audio()
    g = lambda k, d: S.get(k, d)
    lab = P / 'review' / 'pron_lab'
    out_dir = lab / str(1 + sum(1 for d in lab.glob('*') if d.is_dir()) if lab.exists() else 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    beep = 0.25 * np.sin(2 * np.pi * 880 * np.arange(int(0.12 * SR)) / SR)
    gap, sep = np.zeros(int(0.45 * SR)), np.zeros(int(0.35 * SR))
    audio, idx, t = [], [f'# "{a.word}" in: {carrier.format(a.word)}\n', '| # | spelling | seed | at (s) | spoken text |',
                     '|---|---|---|---|---|'], 0.0
    base_seed = int(g('seed', 101))
    for n, v in enumerate(variants, 1):
        raw = carrier.format(v)
        # spelling 1 = exactly what the pipeline says today; the rest replace only this word
        spoken = normalize_egyptian_tts(raw, phon, project_dir=P) if n == 1 else clean_for_tts(raw)
        for k in range(a.seeds):
            x = generate(model, spoken, ref, g('exaggeration', 0.55), g('cfg_weight', 0.52), g('temperature', 0.55),
                         base_seed + k * 7)
            x = x / (np.abs(x).max() + 1e-9) * 0.9
            wavfile.write(out_dir / f'v{n}_s{k + 1}.wav', SR, (x * 32767).astype(np.int16))
            idx.append(f'| {n} | {v} | {k + 1} | {t:.1f} | {spoken} |')
            audio += [x, gap]
            t += (len(x) + len(gap)) / SR
            print(f'spelling {n} seed {k + 1}: {spoken}', flush=True)
        audio += [sep, beep, sep]
        t += (2 * len(sep) + len(beep)) / SR
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    wavfile.write(out_dir / 'all.wav', SR, (np.concatenate(audio) * 32767).astype(np.int16))
    idx.append(f'\nPick: `pron_lab.py {P} --pick "{a.word}=N"` (add --global for every video)')
    (out_dir / 'index.md').write_text('\n'.join(idx) + '\n', encoding='utf-8')
    (out_dir / 'variants.json').write_text(json.dumps({'word': a.word, 'carrier': carrier, 'variants': variants},
                                                      ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'\nListen: {out_dir / "all.wav"}\nOrder:  {out_dir / "index.md"}')


if __name__ == '__main__':
    sys.exit(main())
