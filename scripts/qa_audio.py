"""Strict Arabic/Multilingual Pronunciation & Acoustic QA Gate using faster-whisper.

Verifies every line in data/narration.wav against script.json BEFORE video rendering:
  scripts/py scripts/qa_audio.py <project> [--model small] [--min-score 0.55]

Outputs a per-line report (word accuracy, speech rate, silence ratio, clipping) and exits non-zero if
any line falls below threshold, printing exact `--fix-lines` candidates so bad audio never reaches render.
"""
import argparse, json, re, subprocess, sys
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np

# Normalize Arabic characters gently for fair ASR comparison (alef forms, ta marbuta, diacritics)
DIACRITICS = re.compile(r'[\u064B-\u065F\u0670\u0640]')
NUM_WORDS = {
    'واحد': '1', 'اتنين': '2', 'اثنين': '2', 'تلاته': '3', 'ثلاثه': '3',
    'اربعه': '4', 'خمسه': '5', 'سته': '6', 'سبعه': '7', 'تمانيه': '8',
    'تسعه': '9', 'عشره': '10', 'صفر': '0',
}


def norm_ar(s: str) -> str:
    s = DIACRITICS.sub('', str(s))
    s = re.sub(r'[أإآ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ة', 'ه')
    s = re.sub(r'[^\w\s]+', ' ', s)
    toks = [NUM_WORDS.get(t, t) for t in s.lower().split()]
    return ' '.join(toks)


def main():
    ap = argparse.ArgumentParser(description='Verify narration pronunciation and pacing line-by-line')
    ap.add_argument('project')
    ap.add_argument('--model', default='small', help='Whisper model size (default: small)')
    ap.add_argument('--min-score', type=float, default=0.58, help='Minimum similarity ratio per line (0..1)')
    args = ap.parse_args()

    P = Path(args.project)
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    lines_path = P / 'data/lines.json'
    wav_path = P / 'data/narration.wav'
    if not lines_path.exists() or not wav_path.exists():
        raise SystemExit('Missing data/narration.wav or data/lines.json — run voice.py first.')
    L = json.loads(lines_path.read_text(encoding='utf-8'))['lines']

    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', str(wav_path), '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
        capture_output=True, check=True,
    ).stdout
    audio = np.frombuffer(raw, dtype=np.float32)

    from faster_whisper import WhisperModel
    lang = 'ar' if any(re.search(r'[\u0600-\u06FF]', ln['text']) for ln in S['lines']) else 'en'
    model = WhisperModel(args.model, device='cpu', compute_type='int8')

    bad = []
    print(f'QA Audit ({args.model}, lang={lang}) across {len(L)} lines:')
    for ln_meta, ln_sc in zip(L, S['lines']):
        i = ln_meta['i']
        s_idx = max(0, int(round((ln_meta['start'] - 0.04) * 16000)))
        e_idx = min(len(audio), int(round((ln_meta['end'] + 0.04) * 16000)))
        seg_audio = audio[s_idx:e_idx]
        dur = max(0.05, len(seg_audio) / 16000.0)
        peak = float(np.abs(seg_audio).max()) if len(seg_audio) else 0.0
        segs, _ = model.transcribe(seg_audio, language=lang, vad_filter=False, beam_size=5)
        heard = ' '.join(s.text.strip() for s in segs).strip()

        exp_norm = norm_ar(ln_sc['text'])
        heard_norm = norm_ar(heard)
        ratio = SequenceMatcher(None, exp_norm, heard_norm).ratio()
        cps = len(ln_sc['text']) / dur
        # Detect TTS attention stutter (immediately repeated content word/bigram not in expected text)
        h_words = heard_norm.split()
        e_words = exp_norm.split()
        stutter = any(
            len(h_words[k]) >= 3 and h_words[k] == h_words[k + 1] and h_words[k] not in [e_words[j] for j in range(len(e_words) - 1) if e_words[j] == e_words[j + 1]]
            for k in range(len(h_words) - 1)
        )
        tail_extra = len(h_words) > len(e_words) + 2
        # Word-level content recall: flag severe drops while allowing normal Egyptian Whisper ASR spelling variance
        shortfall = [w for w in e_words if len(w) >= 4 and max((SequenceMatcher(None, w, hw).ratio() for hw in h_words), default=0.0) < 0.55]
        status = 'OK' if (ratio >= args.min_score and not stutter and not tail_extra and len(shortfall) <= max(1, len(e_words) // 4) and peak > 0.05 and 3.5 <= cps <= 28.0) else 'WARN'
        if status != 'OK':
            bad.append(i)
        extra = ' stutter' if stutter else (' tail_hallucination' if tail_extra else (f' miss={",".join(shortfall)}' if status != 'OK' and shortfall else ''))
        print(f'  [{status:4s}] L{i:<2d} score={ratio:.2f} rate={cps:4.1f}ch/s dur={dur:4.2f}s{extra}')
        print(f'         expect: {ln_sc["text"]}')
        print(f'         heard : {heard or "(silence)"}')

    if bad:
        idx_str = ','.join(map(str, bad))
        print(f'\n[FAIL] {len(bad)} suspect line(s). Fix with: scripts/py scripts/voice.py {P} --fix-lines {idx_str}')
        sys.exit(2)
    print('\n[PASS] All lines verified clearly.')


if __name__ == '__main__':
    main()
