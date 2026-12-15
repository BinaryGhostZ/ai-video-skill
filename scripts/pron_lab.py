"""Pronunciation lab: hear several spellings of a hard word in its real sentence, pick the one that sounds right,
and save it to the lexicon so every future video says it that way. Runs in venv-eg (needs the Chatterbox model):

  PY=~/.faceless-shorts/venv-eg/Scripts/python.exe          (Linux/macOS: venv-eg/bin/python)
  $PY scripts/pron_lab.py <project> "قناة" "قَناة" "قنات" "ءناة"     try spellings (the 1st is the word as written)
  $PY scripts/pron_lab.py <project> "الكورتيزول"                    no spellings: as-is · current lexicon · no tashkeel
  $PY scripts/pron_lab.py <project> --batch words.txt               many words, model loaded once; one line per word:
                                                                      word | spelling 2 | spelling 3 ...   (# = comment)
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
    ap.add_argument('--batch', help='file with one word per line: word | spelling 2 | spelling 3 ...')
    ap.add_argument('--pick', help='"word=N": save spelling N (as numbered in index.md)')
    ap.add_argument('--global', dest='global_', action='store_true', help='with --pick: save for every video')
    a = ap.parse_args()
    P = Path(a.project)
    if a.pick:
        return pick(P, a.pick, a.global_)
    if not a.word and not a.batch:
        ap.error('give a word to test, --batch file, or --pick')
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    jobs = [(a.word, a.spellings, a.carrier)] if a.word else []
    if a.batch:
        for ln in Path(a.batch).read_text(encoding='utf-8').splitlines():
            ln = ln.split('#', 1)[0].strip()
            if ln:
                parts = [x.strip() for x in ln.split('|') if x.strip()]
                jobs.append((parts[0], parts[1:], None))
    from egyptian_tts import default_ref_audio, load_model
    model, ref = load_model(), default_ref_audio()
    done = []
    for word, spellings, carrier in jobs:
        out = run_word(P, S, model, ref, word, spellings, carrier, a.seeds)
        if out:
            done.append((word, out))
    print('\n' + '\n'.join(f'{w}: {o / "all.wav"}' for w, o in done))
    print(f'Pick each: pron_lab.py {P} --pick "word=N" (N as numbered in that folder\'s index.md)')


def run_word(P, S, model, ref, word, spellings, carrier, seeds):
    import torch
    from egyptian_tts import generate
    phon = S.get('phonetics') if isinstance(S.get('phonetics'), dict) else None
    if carrier:
        carrier = carrier if '{}' in carrier else carrier + ' {}'
    else:
        line = next((ln['text'] for ln in S['lines'] if word in ln['text']), None)
        if not line:
            print(f'[SKIP] "{word}" is not written like that in any script line: copy it exactly from script.json')
            return None
        carrier = line.replace(word, '{}', 1)
    variants = list(dict.fromkeys([word] + spellings)) if spellings else \
        list(dict.fromkeys([word, apply_lexicon(word, phon, P), strip_harakat(word)]))
    g = lambda k, d: S.get(k, d)
    lab = P / 'review' / 'pron_lab'
    out_dir = lab / str(1 + sum(1 for d in lab.glob('*') if d.is_dir()) if lab.exists() else 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    beep = 0.25 * np.sin(2 * np.pi * 880 * np.arange(int(0.12 * SR)) / SR)
    gap, sep = np.zeros(int(0.45 * SR)), np.zeros(int(0.35 * SR))
    audio, idx, t = [], [f'# "{word}" in: {carrier.format(word)}\n', '| # | spelling | seed | at (s) | spoken text |',
                     '|---|---|---|---|---|'], 0.0
    base_seed = int(g('seed', 101))
    for n, v in enumerate(variants, 1):
        raw = carrier.format(v)
        spoken = normalize_egyptian_tts(raw, phon, project_dir=P) if n == 1 else clean_for_tts(raw)
        for k in range(seeds):
            x = generate(model, spoken, ref, g('exaggeration', 0.55), g('cfg_weight', 0.52), g('temperature', 0.55),
                         base_seed + k * 7)
            x = x / (np.abs(x).max() + 1e-9) * 0.9
            wavfile.write(out_dir / f'v{n}_s{k + 1}.wav', SR, (x * 32767).astype(np.int16))
            idx.append(f'| {n} | {v} | {k + 1} | {t:.1f} | {spoken} |')
            audio += [x, gap]
            t += (len(x) + len(gap)) / SR
            print(f'"{word}" spelling {n} seed {k + 1}: {spoken}', flush=True)
        audio += [sep, beep, sep]
        t += (2 * len(sep) + len(beep)) / SR
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    wavfile.write(out_dir / 'all.wav', SR, (np.concatenate(audio) * 32767).astype(np.int16))
    idx.append(f'\nPick: `pron_lab.py {P} --pick "{word}=N"` (add --global for every video)')
    (out_dir / 'index.md').write_text('\n'.join(idx) + '\n', encoding='utf-8')
    (out_dir / 'variants.json').write_text(json.dumps({'word': word, 'carrier': carrier, 'variants': variants},
                                                      ensure_ascii=False, indent=1), encoding='utf-8')
    return out_dir


if __name__ == '__main__':
    sys.exit(main())
