"""Synthesize Egyptian Arabic speech using AliAbdallah/egyptian-arabic-tts-chatterbox on CUDA/CPU.
Called automatically by voice.py when script.json uses "voice": "eg-chatterbox".
Supports:
  - speed (default 1.0 for crisp articulation without slurring)
  - temperature (default 0.55 for clean pronunciation)
  - exaggeration (global or per-line for scene emotion: calm explanation vs hyped hook/countdown)
  - ref_audio (global or per-line WAV path, or "voice": "clone:<name>" using ~/.faceless-shorts/voices/<name>.wav)
  - --fix-lines 1,6,11  regenerate only specified line indices and RMS-splice them back into data/narration.wav
"""
import argparse, json, os, re, subprocess, tempfile
from pathlib import Path
import numpy as np
from scipy.io import wavfile
import torch
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
from phonetics_ar import normalize_egyptian_tts

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
SR = 24000


def trim(x, thr=0.008):
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x
    a = max(0, idx[0] - int(0.015 * SR))
    b = min(len(x), idx[-1] + int(0.035 * SR))
    return x[a:b]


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
    """Only compress overly long dead pauses while keeping natural breathing room so words never clip."""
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
        y16 = (np.clip(x, -1, 1) * 32767).astype(np.int16)
        wavfile.write(tmp, SR, y16)
        raw = subprocess.run(
            ['ffmpeg', '-v', 'error', '-i', tmp, '-filter:a', f'atempo={speed:.3f}', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
            capture_output=True, check=True,
        ).stdout
        return np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    finally:
        Path(tmp).unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--fix-lines', help='Comma-separated line indices to regenerate and splice into data/narration.wav')
    ap.add_argument('--spot-check', help='Audition only specific line indices into review/spot_check.wav before full narration')
    ap.add_argument('--seed-offset', type=int, default=0, help='Added to base seed when retrying specific lines')
    args = ap.parse_args()
    P = Path(args.project)
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    global_speed = float(S.get('speed', 1.0))

    def resolve_ref(val):
        if not val:
            return None
        if val.startswith('clone:'):
            name = val.split(':', 1)[1]
            for cand in [P / 'voices' / f'{name}.wav', HOME / 'voices' / f'{name}.wav']:
                if cand.exists():
                    return str(cand)
            raise SystemExit(f'Voice clone profile "{name}" not found in {HOME / "voices"}. Run scripts/save_voice.py first.')
        p = Path(val)
        return str(p if p.is_absolute() or not (P / p).exists() else (P / p))

    model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    ckpt = hf_hub_download('AliAbdallah/egyptian-arabic-tts-chatterbox', 'model.safetensors')
    voice_cfg = str(S.get('voice', 'eg-chatterbox'))
    default_ref = resolve_ref(S.get('ref_audio')) or (resolve_ref(voice_cfg) if voice_cfg.startswith('clone:') else None)
    if not default_ref:
        default_ref = hf_hub_download('AliAbdallah/egyptian-arabic-tts-chatterbox', 'reference_audio.wav')
    model.t3.load_state_dict(load_file(ckpt, device=device), strict=False)
    model.t3.eval(); model.s3gen.eval(); model.ve.eval()

    phonetic_map = S.get('phonetics') if isinstance(S.get('phonetics'), dict) else None
    use_phonetics = bool(S.get('normalize_phonetics', True))

    def speech_text(ln):
        if ln.get('tts'):
            return re.sub(r'\.{2,}\s*$', '.', str(ln['tts']).strip()).replace('،،', '،')
        txt = str(ln['text']).strip()
        return normalize_egyptian_tts(txt, phonetic_map, project_dir=P) if use_phonetics else txt

    def say(text, exag=None, cfg=None, temp=None, ref_p=None, seed=None, spd=None):
        base_seed = int(seed if seed is not None else S.get('seed', 101)) + args.seed_offset
        ref_use = resolve_ref(ref_p) or default_ref
        clean_words = re.sub(r'[^\w\s]+', '', text).split()
        wcount = max(2, len(clean_words))
        max_sec = max(5.5, wcount * 0.78)
        best_x = None
        base_temp = float(temp if temp is not None else S.get('temperature', 0.55))
        for attempt in range(3):
            torch.manual_seed(base_seed + attempt * 7)
            with torch.no_grad():
                w = model.generate(
                    text,
                    language_id='ar',
                    audio_prompt_path=ref_use,
                    exaggeration=float(exag if exag is not None else S.get('exaggeration', 0.55)),
                    cfg_weight=float(cfg if cfg is not None else S.get('cfg_weight', 0.52)),
                    temperature=base_temp if attempt == 0 else min(base_temp, 0.48),
                )
            x = trim(w.squeeze().cpu().numpy().astype(np.float64))
            if best_x is None or len(x) < len(best_x):
                best_x = x
            if 0.14 * wcount <= (len(x) / SR) <= max_sec:
                best_x = x
                break
        x = best_x
        is_countdown = sum(1 for nw in ('خمسة', 'أربعة', 'تلاتة', 'اتنين', 'واحد') if nw in text) >= 3
        if S.get('tighten_silences', True) and not is_countdown:
            x = tighten_silences(
                x,
                max_sil=float(S.get('max_silence', 0.26)),
                keep_sil=float(S.get('keep_silence', 0.11)),
            )
        sp = float(spd if spd is not None else (0.88 if is_countdown else global_speed))
        if abs(sp - 1.0) >= 0.01:
            x = trim(atempo(x, sp))
        return x

    spot_set = {int(s.strip()) for s in args.spot_check.split(',') if s.strip()} if args.spot_check else set()
    if spot_set:
        rev = P / 'review'
        rev.mkdir(exist_ok=True)
        chunks = []
        for idx in sorted(spot_set):
            ln = S['lines'][idx]
            sp_txt = speech_text(ln)
            seg = say(sp_txt, exag=ln.get('exaggeration'), cfg=ln.get('cfg_weight'), temp=ln.get('temperature'),
                      ref_p=ln.get('ref_audio'), seed=ln.get('seed'), spd=ln.get('speed'))
            seg = seg / (np.abs(seg).max() + 1e-9) * 0.9
            one_p = rev / f'spot_check_L{idx}.wav'
            wavfile.write(one_p, SR, (seg * 32767).astype(np.int16))
            print(f'[SPOT] L{idx}: {len(seg)/SR:.2f}s -> {one_p} | tts={sp_txt}')
            chunks.append(seg)
            chunks.append(np.zeros(int(0.4 * SR)))
        comb_p = rev / 'spot_check.wav'
        wavfile.write(comb_p, SR, (np.concatenate(chunks) * 32767).astype(np.int16))
        print(f'Spot-check combined audio: {comb_p}')
        return

    fix_set = {int(s.strip()) for s in args.fix_lines.split(',') if s.strip()} if args.fix_lines else set()
    if fix_set and (P / 'data/narration.wav').exists() and (P / 'data/lines.json').exists():
        old_sr, old_i16 = wavfile.read(P / 'data/narration.wav')
        old_wav = (old_i16.astype(np.float64) / 32767.0)
        if old_sr != SR:
            raise SystemExit(f'Expected {SR} Hz in narration.wav, got {old_sr}')
        old_lines = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
        if len(old_lines) != len(S['lines']):
            raise SystemExit(f'--fix-lines requires line count match ({len(old_lines)} in lines.json vs {len(S["lines"])} in script.json)')
        rms_of = lambda a: float(np.sqrt(np.mean(a ** 2)) + 1e-8)
        kept = [old_wav[int(round(old_lines[i]['start'] * SR)):int(round(old_lines[i]['end'] * SR))].copy()
                for i in range(len(old_lines)) if i not in fix_set]
        ref_rms = float(np.median([rms_of(k) for k in kept])) if kept else 0.08
        out = [np.zeros(int(float(S.get('lead', 0.25)) * SR))]
        t = len(out[0]) / SR
        lines = []
        for i, ln in enumerate(S['lines']):
            if i in fix_set:
                seg = say(
                    speech_text(ln),
                    exag=ln.get('exaggeration'),
                    cfg=ln.get('cfg_weight'),
                    temp=ln.get('temperature'),
                    ref_p=ln.get('ref_audio'),
                    seed=ln.get('seed'),
                    spd=ln.get('speed'),
                )
                seg *= ref_rms / rms_of(seg)
            else:
                ol = old_lines[i]
                seg = old_wav[int(round(ol['start'] * SR)):int(round(ol['end'] * SR))].copy()
            st_t = round(t, 3); en_t = round(t + len(seg) / SR, 3)
            lines.append({'i': i, 'text': ln['text'], 'start': st_t, 'end': en_t})
            tag = '[FIXED]' if i in fix_set else '[KEPT] '
            print(f'{tag} {i:2d} {st_t:6.2f}-{en_t:6.2f}  {ln["text"]}', flush=True)
            out.append(seg)
            t += len(seg) / SR
            if i < len(S['lines']) - 1:
                gap = np.zeros(int(float(ln.get('gap', S.get('gap', 0.10))) * SR))
                out.append(gap); t += len(gap) / SR
        out.append(np.zeros(int(float(S.get('outro', 0.28)) * SR)))
    else:
        groups, cur = [], []
        for i, ln in enumerate(S['lines']):
            cur.append(i)
            if re.search(r'[.?!؟:]["\')]*$', ln['text'].strip()) or ln.get('break') or i == len(S['lines']) - 1:
                groups.append(cur)
                cur = []

        out = [np.zeros(int(float(S.get('lead', 0.25)) * SR))]
        t = len(out[0]) / SR
        lines = [None] * len(S['lines'])
        for g in groups:
            full_txt = ' '.join(speech_text(S['lines'][i]) for i in g)
            first_ln = S['lines'][g[0]]
            x = say(
                full_txt,
                exag=first_ln.get('exaggeration'),
                cfg=first_ln.get('cfg_weight'),
                temp=first_ln.get('temperature'),
                ref_p=first_ln.get('ref_audio'),
                seed=first_ln.get('seed'),
                spd=first_ln.get('speed'),
            )
            cuts = [0.0]
            if len(g) > 1:
                lens = np.array([max(1, len(re.sub(r'[^\w]+', '', S['lines'][i]['text']))) for i in g], dtype=float)
                pauses = silences(x, min_len=0.05)
                for c in np.cumsum(lens)[:-1] / lens.sum() * len(x) / SR:
                    near = [p for p in pauses if abs((p[0] + p[1]) / 2 - c) < 0.45]
                    if near:
                        p = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - c))
                        cuts.append((p[0], p[1]))
                    else:
                        cuts.append((c, c))
            n = len(x) / SR
            for j, i in enumerate(g):
                a_t = 0.0 if j == 0 else cuts[j][1]
                b_t = n if j == len(g) - 1 else cuts[j + 1][0]
                if b_t < a_t:
                    b_t = a_t
                lines[i] = {'i': i, 'text': S['lines'][i]['text'], 'start': round(t + a_t, 3), 'end': round(t + b_t, 3)}
                print(f'{i:2d} {lines[i]["start"]:6.2f}-{lines[i]["end"]:6.2f}  {S["lines"][i]["text"]}', flush=True)
            gap = np.zeros(int(float(S['lines'][g[-1]].get('gap', S.get('gap', 0.12))) * SR))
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
    (P / 'data/lines.json').write_text(
        json.dumps({'duration': round(dur, 3), 'voice': voice_cfg, 'speed': global_speed, 'lines': lines}, indent=1, ensure_ascii=False),
        encoding='utf-8',
    )
    print(f'data/narration.wav ({dur:.2f} s, {voice_cfg} x{global_speed}) + data/lines.json. Next: words.py')


if __name__ == '__main__':
    main()
