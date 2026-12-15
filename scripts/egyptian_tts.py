"""Egyptian Arabic narration with AliAbdallah/egyptian-arabic-tts-chatterbox (CUDA, or CPU slowly).
Called by voice.py for "voice": "eg-chatterbox" or "clone:<name>"; runs in ~/.faceless-shorts/venv-eg.

  egyptian_tts.py <project>                      script.json -> data/narration.wav + data/lines.json
  egyptian_tts.py <project> --fix-lines 6,11     regenerate the SENTENCES holding those lines, keep the rest as is
                                                 (lines added at the END of script.json are generated too: --fix-lines 15)
  egyptian_tts.py <project> --spot-check 2,5     audition those sentences into review/spot_check*.wav

Lines are grouped into sentences (a line ending in . ? ! ؟ : closes one; "break": true forces a close) and each
sentence is spoken in ONE pass. Generation settings (exaggeration, cfg_weight, temperature, seed, ref_audio, speed)
come from the sentence's FIRST line, else script.json. Spoken text: the line's "tts" if set, else its "text" through
phonetics_ar (numbers, pause marks, lexicon). Test hard words with pron_lab.py.
"""
import argparse, hashlib, json, os, re, subprocess, tempfile
from pathlib import Path
import numpy as np
from scipy.io import wavfile
import torch
from phonetics_ar import clean_for_tts, finalize_for_model, normalize_egyptian_tts

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
SR = 24000
REPO = 'AliAbdallah/egyptian-arabic-tts-chatterbox'
COUNTDOWN = ('خمسة', 'أربعة', 'تلاتة', 'اتنين', 'واحد')


def trim(x, thr=0.008):
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x
    return x[max(0, idx[0] - int(0.015 * SR)):min(len(x), idx[-1] + int(0.035 * SR))]


def silences(x, thr=0.015, min_len=0.08):
    hop = int(0.01 * SR)
    n = len(x) // hop
    if n <= 0:
        return []
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))
    quiet = rms < thr * (np.abs(x).max() + 1e-9)
    out, st = [], None
    for f, q in enumerate(quiet):
        if q and st is None:
            st = f
        if (not q or f == n - 1) and st is not None:
            if (f - st) * 0.01 >= min_len:
                out.append((st * 0.01, f * 0.01))
            st = None
    return out


def tighten_silences(x, max_sil=0.26, keep_sil=0.11):
    """Shorten dead pauses longer than max_sil to keep_sil (with short fades) so words never clip."""
    pauses = [(a, b) for a, b in silences(x, thr=0.016, min_len=max_sil) if (b - a) > max_sil]
    if not pauses:
        return x
    parts, cur, half_k = [], 0, int(keep_sil * 0.5 * SR)
    for a, b in pauses:
        ia, ib = int(a * SR), int(b * SR)
        if ia <= cur:
            continue
        e1 = min(ib, ia + half_k)
        s2 = max(e1, ib - half_k)
        if e1 > cur:
            seg = x[cur:e1].copy()
            fade = min(int(0.008 * SR), len(seg))
            if fade > 1:
                seg[-fade:] *= np.linspace(1.0, 0.0, fade)
            parts.append(seg)
        cur = s2
    if cur < len(x):
        seg = x[cur:].copy()
        fade = min(int(0.008 * SR), len(seg))
        if fade > 1 and cur > 0:
            seg[:fade] *= np.linspace(0.0, 1.0, fade)
        parts.append(seg)
    return np.concatenate(parts) if parts else x


def atempo(x, speed):
    if abs(speed - 1.0) < 0.01:
        return x
    with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tf:
        tmp = tf.name
    try:
        wavfile.write(tmp, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', tmp, '-filter:a', f'atempo={speed:.3f}', '-ac', '1',
                              '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        return np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    finally:
        Path(tmp).unlink(missing_ok=True)


def load_model(device=None):
    """Chatterbox multilingual + the Egyptian T3 weights (all 292 T3 tensors; text embeddings are the base model's)."""
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
    model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    res = model.t3.load_state_dict(load_file(hf_hub_download(REPO, 'model.safetensors'), device=device), strict=False)
    if res.missing_keys or res.unexpected_keys:   # strict=False would otherwise hide a checkpoint that didn't load
        print(f'[WARN] Egyptian weights: {len(res.missing_keys)} missing / {len(res.unexpected_keys)} unexpected keys')
    model.t3.eval(); model.s3gen.eval(); model.ve.eval()
    return model


def default_ref_audio():
    from huggingface_hub import hf_hub_download
    return hf_hub_download(REPO, 'reference_audio.wav')


def generate(model, text, ref, exaggeration=0.55, cfg_weight=0.52, temperature=0.55, seed=101):
    torch.manual_seed(int(seed))
    with torch.no_grad():
        w = model.generate(finalize_for_model(text), language_id='ar', audio_prompt_path=ref,
                           exaggeration=float(exaggeration), cfg_weight=float(cfg_weight), temperature=float(temperature))
    return trim(w.squeeze().cpu().numpy().astype(np.float64))


def sentence_groups(lines):
    groups, cur = [], []
    for i, ln in enumerate(lines):
        cur.append(i)
        if re.search(r'[.?!؟:]["\')]*$', ln['text'].strip()) or ln.get('break') or i == len(lines) - 1:
            groups.append(cur)
            cur = []
    return groups


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--fix-lines', help='Line indices whose sentences are regenerated and spliced into data/narration.wav')
    ap.add_argument('--spot-check', help='Audition the sentences holding these line indices into review/spot_check*.wav')
    ap.add_argument('--seed-offset', type=int, default=0, help='Added to the seed (a new take for --fix-lines)')
    args = ap.parse_args()
    P = Path(args.project)
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    L = S['lines']
    global_speed = float(S.get('speed', 1.0))
    voice_cfg = str(S.get('voice', 'eg-chatterbox'))
    phonetic_map = S.get('phonetics') if isinstance(S.get('phonetics'), dict) else None
    use_phonetics = bool(S.get('normalize_phonetics', True))

    def resolve_ref(val):
        if not val:
            return None
        if val.startswith('clone:'):
            name = val.split(':', 1)[1]
            for cand in [P / 'voices' / f'{name}.wav', HOME / 'voices' / f'{name}.wav']:
                if cand.exists():
                    return str(cand)
            raise SystemExit(f'Voice clone "{name}" not found in {HOME / "voices"}. Run scripts/save_voice.py first.')
        p = Path(val)
        return str(p if p.is_absolute() or not (P / p).exists() else P / p)

    def speech_text(ln):
        if ln.get('tts'):
            return clean_for_tts(ln['tts'])                 # your spelling, only numbers/pause marks tidied
        return normalize_egyptian_tts(ln['text'], phonetic_map, project_dir=P) if use_phonetics else clean_for_tts(ln['text'])

    model = load_model()
    default_ref = resolve_ref(S.get('ref_audio')) or resolve_ref(voice_cfg if voice_cfg.startswith('clone:') else None) \
        or default_ref_audio()

    cache_dir = P / 'data' / 'tts_cache'

    def say(text, first, fresh=False):
        """One sentence. Up to 3 takes; keep the first whose length is plausible, else the most plausible one.
        Cached by (spoken text, settings, seed): a full re-run only regenerates sentences whose words or settings
        changed (e.g. after a lexicon pick). fresh=True (--fix-lines) always makes a new take."""
        g = lambda k, d: first.get(k, S.get(k, d))
        key = hashlib.sha1(json.dumps([text, REPO, g('exaggeration', 0.55), g('cfg_weight', 0.52), g('temperature', 0.55),
                                       int(g('seed', 101)) + args.seed_offset, first.get('ref_audio') or str(default_ref),
                                       first.get('speed'), global_speed, S.get('tighten_silences', True),
                                       S.get('max_silence', 0.26), S.get('keep_silence', 0.11)],
                                      ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
        cp = cache_dir / f'{key}.npy'
        if cp.exists() and not fresh:
            print(f'[CACHE] {text[:50]}', flush=True)
            return np.load(cp).astype(np.float64)
        x = _say(text, first, g)
        cache_dir.mkdir(parents=True, exist_ok=True)
        np.save(cp, x.astype(np.float32))
        return x

    def _say(text, first, g):
        wcount = max(2, len(re.sub(r'[^\w\s]+', '', text).split()))
        lo, hi = 0.14 * wcount, max(5.5, wcount * 0.78)
        base_temp, takes = float(g('temperature', 0.55)), []
        for attempt in range(3):
            x = generate(model, text, resolve_ref(first.get('ref_audio')) or default_ref, g('exaggeration', 0.55),
                         g('cfg_weight', 0.52), base_temp if attempt == 0 else min(base_temp, 0.48),
                         int(g('seed', 101)) + args.seed_offset + attempt * 7)
            d = len(x) / SR
            takes.append((max(lo - d, d - hi, 0.0), x))
            if lo <= d <= hi:
                break
        x = min(takes, key=lambda t: t[0])[1]
        is_countdown = sum(w in text for w in COUNTDOWN) >= 3
        if S.get('tighten_silences', True) and not is_countdown:
            x = tighten_silences(x, float(S.get('max_silence', 0.26)), float(S.get('keep_silence', 0.11)))
        sp = float(first.get('speed', 0.88 if is_countdown else global_speed))
        return trim(atempo(x, sp)) if abs(sp - 1.0) >= 0.01 else x

    def synth_group(g, fresh=False):
        """-> (audio, [(start, end) of each line inside it])"""
        x = say(' '.join(speech_text(L[i]) for i in g), L[g[0]], fresh)
        n = len(x) / SR
        cuts = [(0.0, 0.0)]
        if len(g) > 1:
            lens = np.array([max(1, len(re.sub(r'[^\w]+', '', L[i]['text']))) for i in g], dtype=float)
            pauses = silences(x, min_len=0.05)
            for c in np.cumsum(lens)[:-1] / lens.sum() * n:
                near = [p for p in pauses if abs((p[0] + p[1]) / 2 - c) < 0.45]
                cuts.append(min(near, key=lambda p: abs((p[0] + p[1]) / 2 - c)) if near else (c, c))
        rel = [(cuts[j][1] if j else 0.0, n if j == len(g) - 1 else cuts[j + 1][0]) for j in range(len(g))]
        return x, [(a, max(a, b)) for a, b in rel]

    parse = lambda s: {int(v) for v in s.split(',') if v.strip()} if s else set()
    groups = sentence_groups(L)
    rms = lambda a: float(np.sqrt(np.mean(a ** 2)) + 1e-8)

    spot = parse(args.spot_check)
    if spot:
        rev = P / 'review'; rev.mkdir(exist_ok=True)
        chunks = []
        for g in [g for g in groups if spot & set(g)]:
            seg, _ = synth_group(g, fresh=True)
            seg = seg / (np.abs(seg).max() + 1e-9) * 0.9
            p = rev / f'spot_check_L{g[0]}-{g[-1]}.wav'
            wavfile.write(p, SR, (seg * 32767).astype(np.int16))
            print(f'[SPOT] L{g[0]}-{g[-1]} {len(seg) / SR:.2f}s -> {p}\n       tts: {" ".join(speech_text(L[i]) for i in g)}')
            chunks += [seg, np.zeros(int(0.5 * SR))]
        wavfile.write(rev / 'spot_check.wav', SR, (np.concatenate(chunks) * 32767).astype(np.int16))
        print(f'All: {rev / "spot_check.wav"}')
        return

    fix = parse(args.fix_lines)
    if fix:
        if not ((P / 'data/narration.wav').exists() and (P / 'data/lines.json').exists()):
            raise SystemExit('--fix-lines needs an earlier data/narration.wav + data/lines.json: run without it first.')
        old_sr, old_i16 = wavfile.read(P / 'data/narration.wav')
        old_wav = old_i16.astype(np.float64) / 32767.0
        old = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
        appended = len(L) > len(old) and all(old[i]['text'] == L[i]['text'] for i in range(len(old)))
        if old_sr != SR or (len(old) != len(L) and not appended):
            raise SystemExit(f'--fix-lines: narration is {old_sr} Hz with {len(old)} lines; script has {len(L)} lines. '
                             'Lines were changed in the middle: regenerate everything.')
        if appended:                     # new lines at the END (e.g. the CTA): generate them, keep everything before
            fix |= set(range(len(old), len(L)))
            print(f'[APPEND] new lines {len(old)}..{len(L) - 1} will be generated; earlier lines are kept')
        old_slice = lambda g: old_wav[int(round(old[g[0]]['start'] * SR)):int(round(old[g[-1]]['end'] * SR))].copy()
        kept = [old_slice(g) for g in groups if not fix & set(g)]
        ref_rms = float(np.median([rms(k) for k in kept])) if kept else None

    out = [np.zeros(int(float(S.get('lead', 0.25)) * SR))]
    t = len(out[0]) / SR
    lines = [None] * len(L)
    for g in groups:
        if fix and not fix & set(g):
            x = old_slice(g)            # the whole sentence, pauses between its cuts included
            rel = [(old[i]['start'] - old[g[0]]['start'], old[i]['end'] - old[g[0]]['start']) for i in g]
            tag = '[KEPT] '
        else:
            x, rel = synth_group(g, fresh=bool(fix))
            if fix and ref_rms:
                x = x * ref_rms / rms(x)
            tag = '[NEW]  ' if fix else ''
        for i, (a, b) in zip(g, rel):
            lines[i] = {'i': i, 'text': L[i]['text'], 'start': round(t + a, 3), 'end': round(t + b, 3)}
            print(f'{tag}{i:2d} {lines[i]["start"]:6.2f}-{lines[i]["end"]:6.2f}  {L[i]["text"]}', flush=True)
        gap = np.zeros(int(float(L[g[-1]].get('gap', S.get('gap', 0.12))) * SR))
        out += [x, gap]
        t += (len(x) + len(gap)) / SR
    out.append(np.zeros(int(float(S.get('outro', 0.28)) * SR)))

    y = np.concatenate(out)
    fade_n = min(int(0.03 * SR), len(y) // 10)
    if fade_n > 1:
        y[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    y = y / (np.abs(y).max() + 1e-9) * 0.9
    (P / 'data').mkdir(exist_ok=True)
    wavfile.write(P / 'data/narration.wav', SR, (y * 32767).astype(np.int16))
    dur = len(y) / SR
    (P / 'data/lines.json').write_text(json.dumps({'duration': round(dur, 3), 'voice': voice_cfg, 'speed': global_speed,
                                                    'lines': lines}, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'data/narration.wav ({dur:.2f} s, {voice_cfg} x{global_speed}) + data/lines.json. Next: words.py')


if __name__ == '__main__':
    main()
