"""Word timings with local Whisper (faster-whisper small.en, MIT) -> data/words.json [{w, line, s, e}].

  scripts/py scripts/words.py <project>                       after voice.py (uses data/narration.wav + data/lines.json)
  scripts/py scripts/words.py <project> --audio my_vo.m4a      YOUR OWN recording: becomes data/narration.wav, and the
                                                               line times (data/lines.json) are rebuilt from what you said

The words keep the SCRIPT's spelling with the times Whisper heard. Words Whisper heard differently ("7" vs "seven")
or missed share the time between their matched neighbours, by length. Also writes data/words.txt to eyeball.

No Whisper (not installed, or its model can't download)? After voice.py the line times are exact anyway, so each
line's words are spread inside it by length, with pauses at commas and full stops (within ~0.1-0.2 s of the speech).
"""
import argparse, json, re, subprocess
from difflib import SequenceMatcher
from pathlib import Path

def norm(w):
    w = re.sub(r'[\u064B-\u065F\u0670]', '', w.lower())
    w = w.replace('أ', 'ا').replace('إ', 'ا').replace('آ', 'ا').replace('ة', 'ه').replace('ى', 'ي')
    return re.sub(r'[^\w]+', '', w)


def align(script_words, heard, t0, t1):
    """script_words: [str]; heard: [(word, s, e)] → [(s, e)] per script word, inside [t0, t1]"""
    a = [norm(w) for w in script_words]; b = [norm(h[0]) for h in heard]
    times = [None] * len(a)
    for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            hs, he = heard[blk.b + k][1], heard[blk.b + k][2]
            if he - hs <= 1.25:
                times[blk.a + k] = (hs, he)
    # fill gaps between matched neighbours, split by word length
    i = 0
    while i < len(a):
        if times[i] is not None: i += 1; continue
        j = i
        while j < len(a) and times[j] is None: j += 1
        lo = times[i - 1][1] if i > 0 else t0; hi = times[j][0] if j < len(a) else t1
        if hi <= lo + 0.03 * (j - i): hi = min(t1, lo + max(0.08, (t1 - lo) * (j - i) / max(1, len(a) - i)))
        if hi <= lo: hi = lo + 0.05 * (j - i)
        L = [max(1, len(a[k])) for k in range(i, j)]; tot = sum(L); c = lo
        for k, l in zip(range(i, j), L): d = (hi - lo) * l / tot; times[k] = (c, c + d * 0.9); c += d
        i = j
    # Guard against Whisper collapsing trailing words into <0.09s/word on a single line
    if any((e - s) < 0.06 for s, e in times) or any((e - s) > 1.35 for s, e in times):
        L = [max(1, len(w)) + 2.0 for w in script_words]; tot = sum(L) or 1; c = t0
        return [(c_ := c, c_ + d * 0.9, c := c_ + d)[:2] for d in ((t1 - t0) * l / tot for l in L)]
    return times


def inline_fallback(P, S):
    L = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']; words = []
    for i, ln in enumerate(S['lines']):
        toks = [w for w in ln['text'].split() if norm(w)]
        wts = [len(norm(w)) + 2.5 + (2.5 if w.endswith((',', '،')) else 4.5 if re.search(r'[.?!؟]$', w) and k < len(toks) - 1 else 0) for k, w in enumerate(toks)]
        lo, hi = L[i]['start'], L[i]['end']; c = lo; tot = sum(wts)
        for w, wt in zip(toks, wts):
            d = (hi - lo) * wt / tot; speak = d - (hi - lo) * (wt - len(norm(w)) - 2.5) / tot
            words.append({'w': w, 'line': i, 's': round(c, 3), 'e': round(c + speak * 0.92, 3)}); c += d
    (P / 'data/words.json').write_text(json.dumps(words, indent=1, ensure_ascii=False), encoding='utf-8')
    (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words), encoding='utf-8')
    print(f'data/words.json: {len(words)} words (spread inside the voice line times)')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('project'); ap.add_argument('--audio'); a = ap.parse_args()
    P = Path(a.project); S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    voice_name = S.get('voice', '')
    if not a.audio and (voice_name.endswith('Neural') or voice_name.startswith(('piper:', 'clone:', 'voicetut:')) or voice_name in ('eg-chatterbox', 'voicetut')):
        if voice_name.endswith('Neural') and (P / 'data/words.json').exists():
            print('data/words.json already aligned by edge-tts WordBoundary')
            return
        if voice_name in ('eg-chatterbox', 'voicetut') or voice_name.startswith(('clone:', 'voicetut:')):
            # Align per-line inside each exact TTS line window using Whisper 'small' Arabic
            try:
                from faster_whisper import WhisperModel
                import numpy as np
                model = WhisperModel('small', device='cpu', compute_type='int8')
                raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(P / 'data/narration.wav'), '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
                segs, _ = model.transcribe(np.frombuffer(raw, dtype=np.float32), language='ar', word_timestamps=True, vad_filter=False)
                heard_all = [(w.word.strip(), w.start + 0.03, w.end) for s in segs for w in s.words]
                L = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
                words, low_conf = [], []
                for i, ln in enumerate(S['lines']):
                    toks = [w for w in ln['text'].split() if norm(w)]
                    if not toks:
                        continue
                    lo, hi = L[i]['start'], L[i]['end']
                    h_line = [h for h in heard_all if (h[1] + h[2]) * 0.5 >= lo - 0.15 and (h[1] + h[2]) * 0.5 <= hi + 0.15]
                    if len(h_line) >= max(2, len(toks) // 2):
                        times = align(toks, h_line, lo, hi)
                        for tok, (s, e) in zip(toks, times):
                            ws = round(min(max(s, lo), hi), 3); we = round(min(max(e, ws + 0.03), hi), 3)
                            words.append({'w': tok, 'line': i, 's': ws, 'e': we})
                        if len(h_line) / max(1, len(toks)) < 0.65:
                            low_conf.append((i, len(h_line), len(toks), ln['text']))
                    else:
                        low_conf.append((i, len(h_line), len(toks), ln['text']))
                        wts = [len(norm(w)) + 2.5 + (2.5 if w.endswith((',', '،')) else 4.5 if re.search(r'[.?!؟]$', w) and k < len(toks) - 1 else 0) for k, w in enumerate(toks)]
                        c = lo; tot = sum(wts) or 1
                        for w, wt in zip(toks, wts):
                            d = (hi - lo) * wt / tot
                            words.append({'w': w, 'line': i, 's': round(c, 3), 'e': round(c + d * 0.9, 3)}); c += d
                (P / 'data/words.json').write_text(json.dumps(words, indent=1, ensure_ascii=False), encoding='utf-8')
                (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words), encoding='utf-8')
                print(f'data/words.json: {len(words)} words (Whisper small per-line Arabic, heard {len(heard_all)})')
                for li, nh, nt, ltxt in low_conf:
                    print(f'[WARN] Line {li} low Whisper match ({nh}/{nt} words) - audition audio & consider: voice.py {P} --fix-lines {li} ({ltxt[:40]})')
                return
            except Exception as e:
                print(f'Whisper base Arabic fallback ({type(e).__name__}: {e})')
        return inline_fallback(P, S)
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel('small.en', device='cpu', compute_type='int8')
    except Exception as e:
        if a.audio or not (P / 'data/lines.json').exists():
            raise SystemExit(f'Whisper is needed for your own recording and could not load: {e}')
        print(f'Whisper unavailable ({type(e).__name__}); spreading words inside the exact line times instead')
        return inline_fallback(P, S)
    if a.audio:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.audio, '-ac', '1', '-ar', '24000', str(P / 'data/narration.wav')], check=True)
    try:   # decode with ffmpeg ourselves (avoids PyAV version problems), 16 kHz mono float32
        import numpy as np
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(P / 'data/narration.wav'), '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        segs, _ = model.transcribe(np.frombuffer(raw, dtype=np.float32), word_timestamps=True, vad_filter=False)
        heard = [(w.word.strip(), w.start + 0.04, w.end) for s in segs for w in s.words]   # Whisper starts run a little early
    except Exception as e:
        if a.audio or not (P / 'data/lines.json').exists():
            raise SystemExit(f'Whisper could not transcribe the recording: {e}')
        print(f'Whisper failed ({type(e).__name__}: {e}); spreading words inside the exact line times instead')
        return inline_fallback(P, S)
    toks = [(w, i) for i, ln in enumerate(S['lines']) for w in ln['text'].split() if norm(w)]
    dur_audio = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(P / 'data/narration.wav')], capture_output=True, text=True).stdout)
    times = align([w for w, _ in toks], heard, 0.0, dur_audio)
    words = [{'w': w, 'line': i, 's': round(s, 3), 'e': round(e, 3)} for (w, i), (s, e) in zip(toks, times)]
    if a.audio or not (P / 'data/lines.json').exists():
        lines = []
        for i, ln in enumerate(S['lines']):
            ws = [w for w in words if w['line'] == i]; lines.append({'i': i, 'text': ln['text'], 'start': ws[0]['s'], 'end': ws[-1]['e']})
        (P / 'data/lines.json').write_text(json.dumps({'duration': round(dur_audio, 3), 'lines': lines}, indent=1))
    else:   # keep every word inside its line's exact TTS window
        L = json.loads((P / 'data/lines.json').read_text())['lines']
        for w in words: lo, hi = L[w['line']]['start'], L[w['line']]['end']; w['s'] = round(min(max(w['s'], lo), hi), 3); w['e'] = round(min(max(w['e'], w['s']), hi), 3)
    (P / 'data/words.json').write_text(json.dumps(words, indent=1))
    (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words))
    print(f'data/words.json: {len(words)} words (Whisper heard {len(heard)})')


if __name__ == '__main__':
    main()
