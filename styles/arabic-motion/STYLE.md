# Arabic Motion Pro: Egyptian & Arabic Reels/Shorts, 9:16

Modern hybrid 2D animation for Arabic/Egyptian Reels, TikTok, and YouTube Shorts. Supports **both** pure code motion graphics AND AI-generated illustrations (e.g. Nano Pro `assets/scene*.jpg` in 9:16 full-bleed or 4:3 framed stage) with Ken Burns motion, kinetic RTL Arabic captions, authentic Egyptian Chatterbox voice, and dynamic scene-reactive music.
- **Strict Character Lock:** When using the channel's Hero, pass [`assets/fekra_hero_ref.jpg`](../../assets/fekra_hero_ref.jpg) (`assets/character.json` 2D style) to EVERY scene prompt—keep consistent 2D linework/clothing across all shots, show anatomy overlays on the Hero rather than strangers, and never introduce secondary characters unless scripted.

## 1. Voice & Articulation Rules (CRITICAL)
- **Primary Crisp Egyptian (`"voice": "voicetut:Tareq"` / `"voicetut:Karim"`):** uses local RTX GPU `VoiceTut-TTS` (`venv-vt`, `mohammedaly22/VoiceTut-TTS`, 380h Egyptian OmniVoice fine-tune) for crisp native consonants and Arabic-English code-switching. Keep `"speed": 1.0–1.03`, `"voicetut_steps": 40`. Fallback option: `"eg-chatterbox"` (`AliAbdallah/egyptian-arabic-tts-chatterbox`).
- **Clear natural speed:** keep `"speed": 1.0` (never push above `1.05`) and `"temperature": 0.48–0.55` so every syllable is crisp and never slurred or hallucinated.
- **Egyptian Phonetics (`voicetut` vs `eg-chatterbox`):**
  - For `voicetut:*`: normal colloquial Egyptian with light shadda works out of the box; use `"قَناتْ <اسم>"` in `"tts"` (auto-handled by `voicetut_tts_runner.py`) for construct-state `قناة` and vowelize ambiguous words like `"مِعْدِتَك"` or `"بِيْفَرَّقْش"`.
  - For `eg-chatterbox`: replace weak/slurred loanwords or heavy `ق` with crisp Egyptian synonyms (`"التمرين"` instead of `"الجيم"`, `"قانون"` instead of `"قاعدة"` where `ق` becomes a glottal stop).
  - Separate negated imperatives (`"ما تستناش"` not `"متستناش"`) and add explicit shadda/harakat on doubled consonants (`"هتنفّذ"`, `"الجدّ بجد"`, `"تتحمّس"`).
  - Isolate foreign names (e.g., `"بتاع ميل روبنز:"`) in their own line before rapid `"عدّ.. خمسة، أربعة، تلاتة، اتنين، واحد!"` countdowns.
  - Fix single bad lines by generating takes (`review/takes/*.wav`), auditioning them, and RMS-splicing them into `data/narration.wav` + `data/lines.json` instead of regenerating working lines.
- **Emotional control:** set `"exaggeration": 0.55` globally and override per-line (`0.48` for calm explanation, `0.68–0.75` for hooks, shock, or `5-4-3-2-1` countdowns).
- **Zero-shot Voice Cloning:** run `scripts/py scripts/save_voice.py recording.m4a myname` and use `"voice": "clone:myname"` (or set `"ref_audio": "path/to/10s_voice.wav"`).
- **Automated Single-Line Fix:** use `scripts/py scripts/voice.py <project> --fix-lines 6,11` + optional per-line `"tts"` field so captions stay clean while Chatterbox speaks phonetic Arabic (`phonetics_ar.py` runs automatically).
- **2.5D Layered Parallax & Motion Kit (`kit.js`):** split hero cutouts (`scripts/py scripts/layer_split.py <project> --keys 4`) and animate independently with `K.drawLayers(assets['4_bg'], assets['4_fg'], { bob, tilt })`. Supports `.mp4`/`.webm` video assets, `K.lineChart`, `K.notifCard`, `K.counterNum`, `K.transitionWipe`, plus `K.meterBar`, `K.physicsScale`, `K.countRing`, `K.ctaBadges`.
- **Custom Foley SFX & Thumbnails:** place `.wav`/`.mp3` files in `sfx/<type>.wav` (or `~/.faceless-shorts/sfx/`) to override procedural SFX in `mix.py`; export cover thumbnails with `node tools/capture.mjs thumb renders/thumb.jpg`.
- **Other Arabic options:** `"ar-EG-ShakirNeural"`, `"ar-EG-SalmaNeural"` (edge-tts), or `"piper:ar_JO-kareem-medium"` (offline CPU).
- **Numbers:** always spell numbers as spoken in Egyptian Arabic (`"اتنين"`, `"خمسة، أربعة، تلاتة، اتنين، واحد"`).

## 2. Visual Layout (9:16, 1080x1920, 30 fps)
- **Top Hook Banner (`y = 0..226`):** set `"banner": ["Yellow line", "White line"]` in `script.json`.
- **Stage (`y = 246..1266` or full 9:16):** use `K.drawStage(assets[k], { mode: 'full' | 'card', zoom, panX, panY, shakeX, shakeY })` for Nano Pro illustrations, layered with `K.pill`, `K.meterBar`, `K.countRing`, `K.glowBox`, `K.redX`, `K.ctaBadges`, `K.sparkleStars`, `K.shockLines`, `bigText`. Keep subtle continuous life motion (`panY: Math.sin(t * 2.2) * 5`) on multi-second holds, and trigger countdown rings `-0.08s` before `Wd('خمسة', ...)` through `Wd('واحد', ...)` so all 5 numbers pop cleanly.
- **Kinetic RTL Captions (`y = 1445`):** `captions.js` handles Arabic RTL word order, `Segoe UI` Bold (`letterSpacing: 0px`), and active spoken word bounce + yellow `*keyword` highlight directly beneath the stage with no dead gap.
- **Image registration:** put `"assets": { "1": "assets/scene1.jpg", ... }` in `script.json` so `main.js` preloads every image before capture.

## 3. Dynamic Audio (`tools/mix.py`)
- `"music": "dynamic"` + `"beatDrop": <seconds>`: warm Lo-Fi pad before `beatDrop`, energetic kick + octave arp after `beatDrop`.
- Studio voice mastering is automatic (`hp 85 Hz`, 2.8 kHz presence lift, soft compression, auto-ducking).
- Extra cues: `riser` (build-up before drops), `boom` (impact hit), `bell` (twin-bell alarm), plus `whoosh`, `pop`, `slam`, `thud`, `tock`, `sparkle`, `zip`, `boing`.
