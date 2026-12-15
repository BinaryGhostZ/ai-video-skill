"""Register or record a clean 24 kHz Egyptian voice cloning reference WAV in ~/.faceless-shorts/voices/<name>.wav.

Examples:
  scripts/py scripts/save_voice.py my_recording.m4a myvoice
  scripts/py scripts/save_voice.py whatsapp_note.ogg myvoice --max-sec 14
"""
import argparse, os, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.io import wavfile

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
VOICES = HOME / 'voices'
SR = 24000


def trim_and_clean(x: np.ndarray, max_sec: float = 16.0) -> np.ndarray:
    """Trim leading/trailing silence, fade edges, RMS-normalize, and cap length for optimal Chatterbox cloning."""
    thr = max(0.008, float(np.abs(x).max()) * 0.03)
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx):
        a = max(0, idx[0] - int(0.05 * SR))
        b = min(len(x), idx[-1] + int(0.08 * SR))
        x = x[a:b]
    max_n = int(max_sec * SR)
    if len(x) > max_n:
        x = x[:max_n]
    fade = min(len(x) // 6, int(0.015 * SR))
    if fade > 1:
        x[:fade] *= np.linspace(0, 1, fade)
        x[-fade:] *= np.linspace(1, 0, fade)
    rms = float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    x = x * (0.09 / rms)
    peak = float(np.abs(x).max() + 1e-9)
    if peak > 0.92:
        x = x * (0.90 / peak)
    return x


def main():
    ap = argparse.ArgumentParser(description='Prepare a clean reference WAV for Chatterbox voice cloning')
    ap.add_argument('audio', help='Input audio file (m4a, mp3, wav, ogg, opus...)')
    ap.add_argument('name', help='Profile name (used as "voice": "clone:<name>" in script.json)')
    ap.add_argument('--max-sec', type=float, default=15.0, help='Maximum clip duration in seconds (recommended 10-15s)')
    ap.add_argument('--start', type=float, default=0.0, help='Optional start offset in seconds')
    args = ap.parse_args()

    src = Path(args.audio)
    if not src.exists():
        raise SystemExit(f'Input audio not found: {src}')

    VOICES.mkdir(parents=True, exist_ok=True)
    out = VOICES / f'{args.name}.wav'

    cmd = ['ffmpeg', '-v', 'error']
    if args.start > 0:
        cmd += ['-ss', str(args.start)]
    cmd += [
        '-i', str(src),
        '-af', 'highpass=f=80,lowpass=f=11000',
        '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-',
    ]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    if len(x) < SR * 3:
        raise SystemExit(f'Clip is too short ({len(x)/SR:.1f}s); record at least 6-15 seconds of clear speech.')
    x = trim_and_clean(x, max_sec=args.max_sec)
    wavfile.write(out, SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))
    print(f'Saved voice profile "{args.name}" ({len(x)/SR:.2f}s) -> {out}')
    print(f'Use it in any script.json with: "voice": "clone:{args.name}"')


if __name__ == '__main__':
    main()
