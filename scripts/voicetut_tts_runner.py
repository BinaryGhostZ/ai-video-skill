"""Synthesize Egyptian Arabic speech using mohammedaly22/VoiceTut-TTS (OmniVoice 380h Egyptian fine-tune).

Called automatically by voice.py when script.json uses:
  "voice": "voicetut" (defaults to speaker "Karim") or "voicetut:<SpeakerName>" (e.g. "voicetut:Tareq")
Supports:
  - clean Egyptian pronunciation + Arabic-English code-switching without Chatterbox slurring
  - --fix-lines 1,4  regenerate only specified lines and splice RMS-matched back into data/narration.wav
"""
import argparse
import json
import os
import re
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile
import torch
from voicetut_tts import VoiceTutTTS
from phonetics_ar import normalize_egyptian_tts

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
SR = 24000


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


def tighten_silences(x, max_sil=0.24, keep_sil=0.10):
    pauses = [(a, b) for a, b in silences(x, thr=0.016, min_len=max_sil) if (b - a) > max_sil]
    if not pauses:
        return x
    parts, cur, half_k = [], 0, int(keep_sil * 0.5 * SR)
    for a, b in pauses:
        ia, ib = int(a * SR), int(b * SR)
        if ia <= cur:
            continue
        e1, s2 = min(ib, ia + half_k), max(min(ib, ia + half_k), ib - half_k)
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


def main():
    ap = argparse.ArgumentParser(description='Synthesize Egyptian narration via VoiceTut-TTS on CUDA/CPU')
    ap.add_argument('project', help='Project directory with script.json')
    ap.add_argument('--fix-lines', help='Comma-separated line indices to regenerate and splice cleanly')
    ap.add_argument('--spot-check', help='Synthesize only specific lines into review/spot_check.wav')
    ap.add_argument('--seed-offset', type=int, default=0)
    args = ap.parse_args()

    P = Path(args.project).resolve()
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    voice_cfg = str(S.get('voice', 'voicetut:Karim'))
    speaker = voice_cfg.split(':', 1)[1].strip() if ':' in voice_cfg else 'Karim'
    global_speed = float(S.get('speed', 1.0))
    num_step = int(S.get('voicetut_steps', 36))

    local_dir = HOME / 'voicetut'
    model_src = str(local_dir) if (local_dir / 'model.safetensors').exists() else 'mohammedaly22/VoiceTut-TTS'
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    dtype = 'bfloat16' if dev == 'cuda' else 'float32'
    os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
    # Windows lacks triton; bypass HF kernel hub downloads so HiggsAudioV2Tokenizer uses native PyTorch CUDA kernels.
    from transformers.modeling_utils import PreTrainedModel
    PreTrainedModel.set_use_kernels = lambda self, *a, **kw: None
    tts = VoiceTutTTS.from_pretrained(model_src, device=dev, dtype=dtype, use_kernels=False)
    src_sr = int(getattr(tts, 'sampling_rate', SR))

    phonetic_map = S.get('phonetics') if isinstance(S.get('phonetics'), dict) else None
    use_phonetics = bool(S.get('normalize_phonetics', True))

    def speech_text(ln):
        if ln.get('tts'):
            return re.sub(r'\.{2,}\s*$', '.', str(ln['tts']).strip()).replace('،،', '،')
        txt = str(ln['text']).strip()
        if use_phonetics:
            # Force crisp /t/ in construct state ("قناة فكرة" -> "قَناتْ فِكْرَة") and colloquial stomach vowel
            txt = re.sub(r'\bقناة\s+(?=[\u0600-\u06FF])', 'قَناتْ ', txt)
            txt = txt.replace('فكرة', 'فِكْرَة').replace('معدتك', 'مِعْدِتَك').replace('بيفرقش', 'بِيْفَرَّقْش')
            txt = normalize_egyptian_tts(txt, phonetic_map, project_dir=P)
        return txt

    def say(text, seed=None, spd=None, line_spk=None):
        sp = float(spd if spd is not None else global_speed)
        if seed is not None:
            torch.manual_seed(int(seed) + args.seed_offset)
        wav = tts.synthesize(
            text,
            speaker=line_spk or speaker,
            speed=sp,
            num_step=num_step,
            normalize=True,
        )
        x = np.asarray(wav, dtype=np.float64).reshape(-1)
        if src_sr != SR and len(x) > 0:
            x = signal.resample_poly(x, SR, src_sr)
        x = trim(x)
        if S.get('tighten_silences', True):
            x = tighten_silences(
                x,
                max_sil=float(S.get('max_silence', 0.24)),
                keep_sil=float(S.get('keep_silence', 0.10)),
            )
        return x

    spot_set = {int(s.strip()) for s in args.spot_check.split(',') if s.strip()} if args.spot_check else set()
    if spot_set:
        rev = P / 'review'
        rev.mkdir(exist_ok=True)
        chunks = []
        for idx in sorted(spot_set):
            ln = S['lines'][idx]
            seg = say(speech_text(ln), seed=ln.get('seed'), spd=ln.get('speed'), line_spk=ln.get('speaker'))
            seg = seg / (np.abs(seg).max() + 1e-9) * 0.9
            one_p = rev / f'spot_check_L{idx}.wav'
            wavfile.write(one_p, SR, (seg * 32767).astype(np.int16))
            print(f'[SPOT] L{idx}: {len(seg)/SR:.2f}s -> {one_p}', flush=True)
            chunks.append(seg); chunks.append(np.zeros(int(0.4 * SR)))
        wavfile.write(rev / 'spot_check.wav', SR, (np.concatenate(chunks) * 32767).astype(np.int16))
        return

    fix_set = {int(s.strip()) for s in args.fix_lines.split(',') if s.strip()} if args.fix_lines else set()
    if fix_set and (P / 'data/narration.wav').exists() and (P / 'data/lines.json').exists():
        old_sr, old_i16 = wavfile.read(P / 'data/narration.wav')
        old_wav = (old_i16.astype(np.float64) / 32767.0)
        old_lines = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
        rms_of = lambda a: float(np.sqrt(np.mean(a ** 2)) + 1e-8)
        kept = [old_wav[int(round(old_lines[i]['start'] * SR)):int(round(old_lines[i]['end'] * SR))].copy()
                for i in range(len(old_lines)) if i not in fix_set]
        ref_rms = float(np.median([rms_of(k) for k in kept])) if kept else 0.08
        out = [np.zeros(int(float(S.get('lead', 0.25)) * SR))]
        t = len(out[0]) / SR
        lines = []
        for i, ln in enumerate(S['lines']):
            if i in fix_set:
                seg = say(speech_text(ln), seed=ln.get('seed'), spd=ln.get('speed'), line_spk=ln.get('speaker'))
                seg *= ref_rms / rms_of(seg)
            else:
                ol = old_lines[i]
                seg = old_wav[int(round(ol['start'] * SR)):int(round(ol['end'] * SR))].copy()
            st_t, en_t = round(t, 3), round(t + len(seg) / SR, 3)
            lines.append({'i': i, 'text': ln['text'], 'start': st_t, 'end': en_t})
            print(f'{"[FIXED]" if i in fix_set else "[KEPT] "} {i:2d} {st_t:6.2f}-{en_t:6.2f}  {ln["text"]}', flush=True)
            out.append(seg)
            t += len(seg) / SR
            if i < len(S['lines']) - 1:
                gap = np.zeros(int(float(ln.get('gap', S.get('gap', 0.12))) * SR))
                out.append(gap); t += len(gap) / SR
        out.append(np.zeros(int(float(S.get('outro', 0.7)) * SR)))
    else:
        out = [np.zeros(int(float(S.get('lead', 0.25)) * SR))]
        t = len(out[0]) / SR
        lines = []
        for i, ln in enumerate(S['lines']):
            seg = say(speech_text(ln), seed=ln.get('seed'), spd=ln.get('speed'), line_spk=ln.get('speaker'))
            st_t, en_t = round(t, 3), round(t + len(seg) / SR, 3)
            lines.append({'i': i, 'text': ln['text'], 'start': st_t, 'end': en_t})
            print(f'{i:2d} {st_t:6.2f}-{en_t:6.2f}  {ln["text"]}', flush=True)
            out.append(seg)
            t += len(seg) / SR
            if i < len(S['lines']) - 1:
                gap = np.zeros(int(float(ln.get('gap', S.get('gap', 0.12))) * SR))
                out.append(gap); t += len(gap) / SR
        out.append(np.zeros(int(float(S.get('outro', 0.7)) * SR)))

    y = np.concatenate(out)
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
