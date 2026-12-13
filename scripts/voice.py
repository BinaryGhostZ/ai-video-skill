"""Narration for $0 on this computer: Kokoro-82M text-to-speech (Apache-2.0) via kokoro-onnx. No account, no API.

  scripts/py scripts/voice.py <project>          script.json -> data/narration.wav + data/lines.json (exact line times)
  scripts/py scripts/voice.py --list             voices that narrate well
  scripts/py scripts/voice.py --download         only fetch the model files (~340 MB, once)

script.json: { "voice": "am_michael", "speed": 1.05, "lead": 0.45, "outro": 0.9, "gap": 0.32,
               "lines": [ { "text": "What if you swallow gum?", "caps": "...", "gap": 0.3 }, ... ] }
One line = one CUT, not one sentence: a sentence can run across several lines ("It slides down your throat and lands
in your stomach," / "where acid gets to work on it."). Lines are grouped into whole sentences and each sentence is
spoken in ONE pass, so the intonation flows naturally; then every cut inside a sentence is found in the audio (snapped
to the nearest pause, else placed by length). "gap" (on a sentence's last line) = the pause after that sentence.
Write numbers the way they're SAID. Then run words.py for the word timings.
"""
import argparse, json, os, re, sys, urllib.request
from pathlib import Path
import numpy as np
from scipy.io import wavfile

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
KDIR = HOME / 'kokoro'
FILES = {
    'kokoro-v1.0.onnx': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx',
    'voices-v1.0.bin': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin',
}
GOOD = {
    'am_michael': 'US male, steady explainer (default)', 'am_puck': 'US male, lively, playful', 'am_fenrir': 'US male, deeper',
    'am_onyx': 'US male, low', 'af_heart': 'US female, warm (best overall)', 'af_bella': 'US female, bright',
    'af_nicole': 'US female, soft and close', 'bm_george': 'UK male, documentary', 'bm_fable': 'UK male, storyteller',
    'bf_emma': 'UK female, calm',
    'ar-EG-ShakirNeural': 'Egyptian Arabic male (edge-tts, free)',
    'ar-EG-SalmaNeural': 'Egyptian Arabic female (edge-tts, free)',
    'ar-SA-HamedNeural': 'Saudi Arabic male (edge-tts, free)',
    'piper:ar_JO-kareem-medium': 'Arabic male (local offline Piper ONNX)',
    'eg-chatterbox': 'Authentic Egyptian Arabic male (local GPU Chatterbox fine-tune)',
    'voicetut:Karim': 'Crisp native Egyptian Arabic male (local GPU VoiceTut-TTS 380h)',
    'voicetut:Tareq': 'Energetic native Egyptian Arabic male (local GPU VoiceTut-TTS 380h)',
    'voicetut:Mohammed': 'Modern Egyptian Arabic male with English code-switch (VoiceTut-TTS)',
}
SR = 24000


def _tighten_silences(x, bounds, max_sil=0.10, keep_sil=0.045):
    """Shorten dead pauses longer than max_sil down to keep_sil (with smooth fade) and remap WordBoundary timings."""
    pauses = [(a, b) for a, b in silences(x, thr=0.018, min_len=max_sil) if (b - a) > max_sil]
    if not pauses:
        return x, bounds
    parts, shifts = [], []
    cur = 0
    removed = 0.0
    half_k = int(keep_sil * 0.5 * SR)
    for a, b in pauses:
        ia, ib = int(a * SR), int(b * SR)
        if ia <= cur:
            continue
        # keep speech up to ia + half_k, then cut to ib - half_k
        e1 = min(ib, ia + half_k)
        s2 = max(e1, ib - half_k)
        if e1 > cur:
            seg = x[cur:e1].copy()
            fade = min(int(0.006 * SR), len(seg))
            if fade > 1:
                seg[-fade:] *= np.linspace(1.0, 0.0, fade)
            parts.append(seg)
        cut_s = (s2 - e1) / SR
        if cut_s > 0:
            shifts.append((e1 / SR, s2 / SR, removed))
            removed += cut_s
        cur = s2
    if cur < len(x):
        seg = x[cur:].copy()
        fade = min(int(0.006 * SR), len(seg))
        if fade > 1 and cur > 0:
            seg[:fade] *= np.linspace(0.0, 1.0, fade)
        parts.append(seg)
    y = np.concatenate(parts) if parts else x

    def _remap(t):
        r = 0.0
        for e1_t, s2_t, prev_r in shifts:
            if t < e1_t:
                return t - r
            if t < s2_t:
                return e1_t - prev_r
            r = prev_r + (s2_t - e1_t)
        return t - r

    new_bounds = [(w, max(0.0, _remap(s)), max(0.0, _remap(e))) for w, s, e in bounds]
    return y, new_bounds


def _edge_tts_sentence(text, voice, speed, pitch='+0Hz', tighten=True):
    import asyncio, subprocess, tempfile, time
    import edge_tts

    pct = int(round((float(speed) - 1.0) * 100))
    rate = f'{pct:+d}%'

    async def _run():
        comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary='WordBoundary')
        audio = bytearray()
        bounds = []
        async for chunk in comm.stream():
            if chunk['type'] == 'audio':
                audio.extend(chunk['data'])
            elif chunk['type'] == 'WordBoundary':
                bounds.append((chunk['text'], chunk['offset'] / 1e7, (chunk['offset'] + chunk['duration']) / 1e7))
        return bytes(audio), bounds

    mp3_bytes, bounds = b'', []
    for attempt in range(5):
        try:
            mp3_bytes, bounds = asyncio.run(_run())
            if mp3_bytes:
                break
        except Exception:
            if attempt == 4:
                raise
            time.sleep(1.5 * (attempt + 1))
    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tf:
        tf.write(mp3_bytes)
        tmp_mp3 = tf.name
    try:
        raw = subprocess.run(
            ['ffmpeg', '-v', 'error', '-i', tmp_mp3, '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'],
            capture_output=True, check=True,
        ).stdout
    finally:
        Path(tmp_mp3).unlink(missing_ok=True)
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    idx = np.where(np.abs(x) > 0.008)[0]
    lead_cut = max(0, idx[0] - int(0.01 * SR)) / SR if len(idx) else 0.0
    x = trim(x)
    bounds = [(w, max(0.0, s - lead_cut), max(0.0, e - lead_cut)) for w, s, e in bounds]
    if tighten:
        x, bounds = _tighten_silences(x, bounds)
    return x, bounds


def _piper_sentence(text, model_name, speed):
    from piper import PiperVoice
    from piper.config import SynthesisConfig
    from scipy import signal

    pdir = HOME / 'piper'
    model_path = pdir / f'{model_name}.onnx'
    if not model_path.exists():
        raise SystemExit(f'Piper model not found: {model_path}')
    pv = PiperVoice.load(str(model_path))
    syn = SynthesisConfig(length_scale=1.0 / max(0.5, float(speed)))
    chunks = [c.audio_float_array for c in pv.synthesize(text, syn_config=syn)]
    x = np.concatenate(chunks).astype(np.float64) if chunks else np.zeros(int(0.2 * SR))
    if pv.config.sample_rate != SR:
        x = signal.resample_poly(x, SR, pv.config.sample_rate)
    return trim(x)


def _split_words(text):
    return [w for w in text.split() if re.sub(r'[^\w]+', '', w)]


def ensure_models():
    KDIR.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        p = KDIR / name
        if p.exists() and p.stat().st_size > 1_000_000: continue
        print(f'downloading {name} (once)...', flush=True)
        tmp = p.with_suffix('.part'); urllib.request.urlretrieve(url, tmp); tmp.rename(p)


def trim(x, thr=0.008):
    """cut leading/trailing silence so line start/end times are exact"""
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx): return x
    a = max(0, idx[0] - int(0.01 * SR)); b = min(len(x), idx[-1] + int(0.03 * SR)); return x[a:b]


def silences(x, thr=0.012, min_len=0.06):
    """pauses inside speech: [(start_s, end_s)] where the 10 ms RMS stays under thr for >= min_len"""
    hop = int(0.01 * SR); n = len(x) // hop
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1)); quiet = rms < thr * np.abs(x).max()
    out, st = [], None
    for f, q in enumerate(quiet):
        if q and st is None: st = f
        if (not q or f == n - 1) and st is not None:
            if (f - st) * 0.01 >= min_len: out.append((st * 0.01, f * 0.01))
            st = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project', nargs='?'); ap.add_argument('--list', action='store_true'); ap.add_argument('--download', action='store_true')
    ap.add_argument('--voice'); ap.add_argument('--speed', type=float)
    ap.add_argument('--fix-lines', help='Regenerate only specific line indices (e.g. 1,6,11) for eg-chatterbox / clone:<name>')
    ap.add_argument('--spot-check', help='Audition only specified line indices into review/spot_check.wav before full render (e.g. 2,5)')
    ap.add_argument('--seed-offset', type=int, default=0, help='Seed offset when regenerating fixed lines')
    a = ap.parse_args()
    if a.list:
        for k, v in GOOD.items(): print(f'{k:12s} {v}')
        vdir = HOME / 'voices'
        if vdir.exists():
            for vf in sorted(vdir.glob('*.wav')):
                print(f'clone:{vf.stem:6s} Custom zero-shot clone ({vf})')
        return
    if a.download: ensure_models(); return
    if not a.project: ap.error('project folder missing')
    P = Path(a.project); S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    voice = a.voice or S.get('voice', 'am_michael'); speed = a.speed or S.get('speed', 1.0)
    if voice == 'voicetut' or voice.startswith('voicetut:'):
        import subprocess
        venv_vt = HOME / 'venv-vt' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        py_vt = str(venv_vt) if venv_vt.exists() else sys.executable
        cmd = [py_vt, str(Path(__file__).with_name('voicetut_tts_runner.py')), str(P)]
        if a.fix_lines:
            cmd += ['--fix-lines', a.fix_lines]
        if a.spot_check:
            cmd += ['--spot-check', a.spot_check]
        if a.seed_offset:
            cmd += ['--seed-offset', str(a.seed_offset)]
        subprocess.run(cmd, check=True)
        return
    if voice == 'eg-chatterbox' or voice.startswith('clone:'):
        import subprocess
        venv_eg = HOME / 'venv-eg' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        py_eg = str(venv_eg) if venv_eg.exists() else sys.executable
        cmd = [py_eg, str(Path(__file__).with_name('egyptian_tts.py')), str(P)]
        if a.fix_lines:
            cmd += ['--fix-lines', a.fix_lines]
        if a.spot_check:
            cmd += ['--spot-check', a.spot_check]
        if a.seed_offset:
            cmd += ['--seed-offset', str(a.seed_offset)]
        subprocess.run(cmd, check=True)
        # Auto-QA: Whisper re-hears each line; sentences with a suspect line get a new take (2 tries), then a final report.
        # Threshold = qa_audio's ("qa_min_score" in script.json): Whisper small mishears Egyptian, so a strict score
        # re-rolls lines that were fine.
        if not a.fix_lines and not a.spot_check and S.get('auto_qa_retry', True):
            qa = [sys.executable, str(Path(__file__).with_name('qa_audio.py')), str(P), '--min-score', str(S.get('qa_min_score', 0.62))]
            for offset in (13, 29, None):
                res = subprocess.run(qa, capture_output=True, text=True)
                bad = sorted({m for ln in res.stdout.splitlines() if ln.strip().startswith('[WARN]') for m in re.findall(r'L(\d+)', ln)}, key=int)
                if not bad or offset is None:
                    print(res.stdout.strip() if bad else '[AUTO-QA] all lines pass', flush=True)
                    break
                print(f'[AUTO-QA] new take for the sentences holding lines {",".join(bad)} (seed_offset={offset})', flush=True)
                subprocess.run([py_eg, str(Path(__file__).with_name('egyptian_tts.py')), str(P), '--fix-lines', ','.join(bad), '--seed-offset', str(offset)], check=True)
        return
    pitch = S.get('pitch', '+0Hz'); tighten = S.get('tighten_silences', True)
    is_edge = voice.endswith('Neural')
    is_piper = voice.startswith('piper:')
    if not (is_edge or is_piper):
        ensure_models(); from kokoro_onnx import Kokoro
    k = None if (is_edge or is_piper) else Kokoro(str(KDIR / 'kokoro-v1.0.onnx'), str(KDIR / 'voices-v1.0.bin'))
    lang = 'en-gb' if voice.startswith('b') else 'en-us'
    say = lambda text: (
        _piper_sentence(text, voice.split(':', 1)[1], speed) if is_piper
        else trim(np.asarray(k.create(text, voice=voice, speed=speed, lang=lang)[0], dtype=np.float64))
    )
    # group the lines into whole sentences (a line ending in . ? ! ؟ closes one; "break": true forces a close)
    groups, cur = [], []
    for i, ln in enumerate(S['lines']):
        cur.append(i)
        if re.search(r'[.?!؟]["\')]*$', ln['text'].strip()) or ln.get('break') or i == len(S['lines']) - 1: groups.append(cur); cur = []
    out = [np.zeros(int(S.get('lead', 0.4) * SR))]; t = len(out[0]) / SR; lines = [None] * len(S['lines']); edge_words = []
    for g in groups:
        full_txt = ' '.join(S['lines'][i]['text'] for i in g)
        if is_edge:
            x, bounds = _edge_tts_sentence(full_txt, voice, speed, pitch=pitch, tighten=tighten)
            n = len(x) / SR
            line_toks = [_split_words(S['lines'][i]['text']) for i in g]
            tot_toks = sum(len(ws) for ws in line_toks) or 1
            cuts = [0.0]
            if len(g) > 1:
                acc = 0
                for j in range(len(g) - 1):
                    acc += len(line_toks[j])
                    b_idx = min(len(bounds) - 1, round(acc * len(bounds) / tot_toks)) if bounds else -1
                    if 0 < b_idx < len(bounds):
                        prev_e = bounds[b_idx - 1][2]; next_s = bounds[b_idx][1]
                        cuts.append((min(prev_e, next_s), max(prev_e, next_s)))
                    else:
                        c = n * acc / tot_toks; cuts.append((c, c))
            w_cursor = 0
            for j, i in enumerate(g):
                a_t = 0.0 if j == 0 else cuts[j][1]; b_t = n if j == len(g) - 1 else cuts[j + 1][0]
                if b_t < a_t: b_t = a_t
                lines[i] = {'i': i, 'text': S['lines'][i]['text'], 'start': round(t + a_t, 3), 'end': round(t + b_t, 3)}
                ws = line_toks[j]
                if bounds and len(bounds) == tot_toks:
                    for tok in ws:
                        _, ws_s, ws_e = bounds[w_cursor]; w_cursor += 1
                        edge_words.append({'w': tok, 'line': i, 's': round(t + max(a_t, ws_s), 3), 'e': round(t + min(b_t, max(ws_s + 0.04, ws_e)), 3)})
                else:
                    # proportional fallback inside exact line window
                    lens = [max(1, len(re.sub(r'[^\w]+', '', w))) + 2 for w in ws]; lsum = sum(lens) or 1; c_t = t + a_t
                    for tok, ln_w in zip(ws, lens):
                        d_t = max(0.04, (b_t - a_t) * ln_w / lsum)
                        edge_words.append({'w': tok, 'line': i, 's': round(c_t, 3), 'e': round(c_t + d_t * 0.92, 3)}); c_t += d_t
                print(f'{i:2d} {lines[i]["start"]:6.2f}-{lines[i]["end"]:6.2f}  {S["lines"][i]["text"]}', flush=True)
        else:
            x = say(full_txt)
            cuts = [0.0]
            if len(g) > 1:                                    # find each cut inside the sentence
                lens = np.array([len(say(S['lines'][i]['text'])) for i in g], dtype=float)
                pauses = silences(x)
                for c in np.cumsum(lens)[:-1] / lens.sum() * len(x) / SR:
                    near = [p for p in pauses if abs((p[0] + p[1]) / 2 - c) < 0.4]
                    if near: p = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - c)); cuts.append((p[0], p[1]))
                    else: cuts.append((c, c))
            n = len(x) / SR
            for j, i in enumerate(g):
                a = 0.0 if j == 0 else cuts[j][1]; b = n if j == len(g) - 1 else cuts[j + 1][0]
                lines[i] = {'i': i, 'text': S['lines'][i]['text'], 'start': round(t + a, 3), 'end': round(t + b, 3)}
                print(f'{i:2d} {lines[i]["start"]:6.2f}-{lines[i]["end"]:6.2f}  {S["lines"][i]["text"]}', flush=True)
        gap = np.zeros(int(float(S['lines'][g[-1]].get('gap', S.get('gap', 0.3))) * SR))
        out += [x, gap]; t += (len(x) + len(gap)) / SR
    outro = np.zeros(int(float(S.get('outro', 0.9)) * SR)); out.append(outro)
    y = np.concatenate(out); y = y / (np.abs(y).max() + 1e-9) * 0.9
    (P / 'data').mkdir(exist_ok=True)
    wavfile.write(P / 'data/narration.wav', SR, (y * 32767).astype(np.int16))
    dur = len(y) / SR
    (P / 'data/lines.json').write_text(json.dumps({'duration': round(dur, 3), 'voice': voice, 'speed': speed, 'lines': lines}, indent=1, ensure_ascii=False), encoding='utf-8')
    if is_edge and edge_words:
        (P / 'data/words.json').write_text(json.dumps(edge_words, indent=1, ensure_ascii=False), encoding='utf-8')
        (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in edge_words), encoding='utf-8')
    print(f'data/narration.wav ({dur:.2f} s, {voice} x{speed}) + data/lines.json. Next: words.py')


if __name__ == '__main__':
    main()
