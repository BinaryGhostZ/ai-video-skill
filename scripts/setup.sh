#!/bin/bash
# One-time setup. Safe to re-run. Prints "All set" when everything works (all free).
#   bash setup.sh            Node.js 22+, ffmpeg, Chrome · ~/.faceless-shorts/venv (numpy, scipy, kokoro-onnx,
#                            faster-whisper, opencv, rembg) · Kokoro voice (~340 MB) · Whisper small.en + small (Arabic)
#   bash setup.sh --arabic   + edge-tts, piper (CPU Arabic voices)
#   bash setup.sh --gpu      + NVIDIA envs (CUDA 12.8 PyTorch, works on RTX 50xx): venv-eg (eg-chatterbox, depth,
#                            LivePortrait, upscale.py), venv-vt (VoiceTut), LivePortrait code + weights (~10 GB)
set -u
ok=1; say() { printf '%-12s %s\n' "$1" "$2"; }
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
SKILL="$(cd "$(dirname "$0")/.." && pwd)"; FH="${FACELESS_HOME:-$HOME/.faceless-shorts}"; VENV="$FH/venv"
NODE_V=$(node -v 2>/dev/null | sed 's/v//' | cut -d. -f1)
if [ -n "$NODE_V" ] && [ "$NODE_V" -ge 22 ]; then say node "ok ($(node -v))"; else say node "MISSING or too old: need Node.js 22+ (nodejs.org, or: brew install node)"; ok=0; fi
if command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null; then say ffmpeg ok; else say ffmpeg "MISSING (brew install ffmpeg · winget install ffmpeg · sudo apt install ffmpeg)"; ok=0; fi
CH=""; for p in "${CHROME:-}" "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" "/Applications/Chromium.app/Contents/MacOS/Chromium" "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" /usr/bin/google-chrome /usr/bin/google-chrome-stable /usr/bin/chromium /usr/bin/chromium-browser /snap/bin/chromium "/c/Program Files/Google/Chrome/Application/chrome.exe"; do [ -n "$p" ] && [ -x "$p" ] && CH="$p" && break; done
if [ -n "$CH" ]; then say chrome ok; else say chrome "MISSING (install Google Chrome from google.com/chrome, or set CHROME=/path/to/chrome)"; ok=0; fi
PYBIN=""; for p in python3.12 python3.11 python3.10 python3 python "py -3"; do $p -c "import sys; assert sys.version_info >= (3, 10)" >/dev/null 2>&1 && PYBIN=$p && break; done   # Windows: python / py -3
mkdir -p "$FH"
if [ ! -x "$VENV/bin/python" ] && [ ! -x "$VENV/Scripts/python.exe" ]; then
  echo "building the Python env in $VENV (a few minutes)..."
  if command -v uv >/dev/null; then uv venv --python 3.11 "$VENV" >/dev/null 2>&1 || uv venv "$VENV" >/dev/null 2>&1
  elif [ -n "$PYBIN" ]; then $PYBIN -m venv "$VENV"; fi
fi
PY="$VENV/bin/python"; [ -x "$PY" ] || PY="$VENV/Scripts/python.exe"
CHECK="import numpy, scipy, kokoro_onnx, faster_whisper, cv2, rembg"
if [ -x "$PY" ]; then
  if ! "$PY" -c "$CHECK" 2>/dev/null; then
    if command -v uv >/dev/null; then uv pip install --python "$PY" -q numpy scipy kokoro-onnx faster-whisper opencv-python-headless rembg >/dev/null 2>&1
    else "$PY" -m pip install -q --upgrade pip >/dev/null 2>&1; "$PY" -m pip install -q numpy scipy kokoro-onnx faster-whisper opencv-python-headless rembg >/dev/null 2>&1; fi
  fi
  if "$PY" -c "$CHECK" 2>/dev/null; then say python-env "ok ($VENV)"; else say python-env "BROKEN: run  $PY -m pip install numpy scipy kokoro-onnx faster-whisper opencv-python-headless rembg"; ok=0; fi
  if "$PY" "$SKILL/scripts/voice.py" --download >/dev/null 2>&1; then say voice "ok (Kokoro, $FH/kokoro)"; else say voice "model download FAILED (check the internet connection, re-run)"; ok=0; fi
  if "$PY" -c "from faster_whisper import WhisperModel as W; W('small.en', device='cpu', compute_type='int8'); W('small', device='cpu', compute_type='int8')" >/dev/null 2>&1; then say whisper "ok (small.en + small for Arabic)"; else say whisper "model download FAILED (re-run setup.sh)"; ok=0; fi
  if [ "${1:-}" = "--arabic" ]; then
    echo "installing Arabic TTS helpers (edge-tts, piper-tts, multilingual Whisper base)..."
    if command -v uv >/dev/null; then uv pip install --python "$PY" -q edge-tts piper-tts >/dev/null 2>&1
    else "$PY" -m pip install -q edge-tts piper-tts >/dev/null 2>&1; fi
    "$PY" -c "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8')" >/dev/null 2>&1 && say whisper-ar "ok (base)"
    mkdir -p "$FH/piper"
    if [ ! -f "$FH/piper/ar_JO-kareem-medium.onnx" ]; then
      curl -sSL -o "$FH/piper/ar_JO-kareem-medium.onnx" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx"
      curl -sSL -o "$FH/piper/ar_JO-kareem-medium.onnx.json" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ar/ar_JO/kareem/medium/ar_JO-kareem-medium.onnx.json"
    fi
    say arabic-tts "ok (edge-tts + piper)"
  fi
else say python-env "MISSING: install Python 3.10+ (python.org) or uv (docs.astral.sh/uv)"; ok=0; fi
if [ "${1:-}" = "--gpu" ] && [ $ok = 1 ]; then
  # Same stack as the working dev PC. chatterbox-tts pins torch 2.6 (no RTX 50xx kernels), so it goes in with
  # --no-deps on top of CUDA 12.8 torch, followed by its other requirements (gradio left out: not used).
  TORCH="torch==2.11.0 torchaudio==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128"
  mkvenv() { [ -x "$1/bin/python" ] || [ -x "$1/Scripts/python.exe" ] || { echo "building $1 (several GB, takes a while)..."; if command -v uv >/dev/null; then uv venv --python 3.11 "$1" >/dev/null 2>&1; else $PYBIN -m venv "$1"; fi; }; P="$1/bin/python"; [ -x "$P" ] || P="$1/Scripts/python.exe"; "$P" -m pip install -q --upgrade pip >/dev/null 2>&1; }
  mkvenv "$FH/venv-eg"; EG="$P"
  "$EG" -m pip install -q $TORCH && \
  "$EG" -m pip install -q --no-deps chatterbox-tts==0.1.7 && \
  "$EG" -m pip install -q "numpy<2" librosa==0.11.0 s3tokenizer transformers==5.2.0 diffusers==0.29.0 resemble-perth \
      conformer==0.3.2 safetensors==0.5.3 spacy-pkuseg pykakasi==2.3.0 pyloudnorm omegaconf huggingface_hub scipy \
      spandrel opencv-python-headless tyro pykalman onnxruntime imageio imageio-ffmpeg
  if "$EG" -c "import torch, chatterbox.mtl_tts, spandrel, transformers; assert torch.cuda.is_available()" 2>/dev/null; then say venv-eg "ok (CUDA $("$EG" -c 'import torch; print(torch.cuda.get_device_name(0))'))"; else say venv-eg "BROKEN or no CUDA GPU: see the pip output above"; ok=0; fi
  mkvenv "$FH/venv-vt"; VT="$P"
  "$VT" -m pip install -q $TORCH && "$VT" -m pip install -q voicetut-tts==0.1.1 transformers accelerate librosa scipy soundfile
  "$VT" -c "import voicetut_tts, torch" 2>/dev/null && say venv-vt ok || { say venv-vt "BROKEN (VoiceTut is optional)"; }
  LP="$FH/liveportrait"
  [ -f "$LP/inference.py" ] || git clone -q --depth 1 https://github.com/KwaiVGI/LivePortrait "$LP"
  "$EG" -c "from huggingface_hub import snapshot_download as d; d('KwaiVGI/LivePortrait', local_dir=r'$LP/pretrained_weights', allow_patterns=['insightface/*', 'liveportrait/*'])" >/dev/null 2>&1 \
    && say liveportrait ok || { say liveportrait "weights download FAILED (re-run setup.sh --gpu)"; ok=0; }
fi
chmod +x "$SKILL"/scripts/*.sh "$SKILL"/scripts/py 2>/dev/null
[ $ok = 1 ] && echo "All set" || { echo "Fix the MISSING items above, then run setup.sh again."; exit 1; }
