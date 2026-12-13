# Arabic Motion Pro: Egyptian & Arabic Reels/Shorts, 9:16

**Hero:** required (the channel Hero in every scene with a person; anatomy drawn on him)

Modern hybrid 2D animation for Arabic/Egyptian Reels, TikTok, and YouTube Shorts. Supports **both** pure code motion graphics AND AI-generated illustrations (e.g. Nano Pro `assets/scene*.jpg` in 9:16 full-bleed or 4:3 framed stage) with Ken Burns motion, kinetic RTL Arabic captions, authentic Egyptian Chatterbox voice, and dynamic scene-reactive music.
- **Strict Character Lock:** When using the channel's Hero, pass [`assets/fekra_hero_ref.jpg`](../../assets/fekra_hero_ref.jpg) (`assets/character.json` 2D style) to EVERY scene prompt—keep consistent 2D linework/clothing across all shots, show anatomy overlays on the Hero rather than strangers, and never introduce secondary characters unless scripted.

## 1. Voice & Articulation Rules (CRITICAL)
- **Authentic Egyptian (`"voice": "eg-chatterbox"`):** uses local RTX GPU Chatterbox fine-tune (`AliAbdallah/egyptian-arabic-tts-chatterbox`) as the channel's primary natural Egyptian voice (optional alternate `voicetut:Tareq` / `voicetut:Karim` also available).
- **Clear natural speed:** keep `"speed": 1.0` (never push above `1.05`) and `"temperature": 0.48–0.55` so every syllable is crisp and never slurred or hallucinated.
- **Egyptian Phonetics (`eg-chatterbox`):** `phonetics_ar.py` spells numbers in Egyptian, turns `..` into commas and applies the lexicon. A word that comes out wrong: `pron_lab.py` (see SKILL.md "Fixing a mispronounced word"), pick by ear, save to the lexicon. Write separated negatives (`ما تستناش`), shadda on the one doubled letter (`هتنفّذ`), and a comma before a foreign name (`بتاع، ميل روبنز`); skip full tashkeel and case endings.
- **Emotional control:** set `"exaggeration": 0.55` globally and override per-line (`0.48` for calm explanation, `0.68–0.75` for hooks, shock, or `5-4-3-2-1` countdowns).
- **Zero-shot Voice Cloning:** run `scripts/py scripts/save_voice.py recording.m4a myname` and use `"voice": "clone:myname"` (or set `"ref_audio": "path/to/10s_voice.wav"`).
- **Single-sentence fix:** `scripts/py scripts/voice.py <project> --fix-lines 6,11` re-takes the sentences holding those lines; per-line `"tts"` (spoken text) keeps captions clean when a line must be said differently.
- **2.5D Layered Parallax & Motion Kit (`kit.js`):** split hero cutouts (`scripts/py scripts/layer_split.py <project> --keys 4`) and animate independently with `K.drawLayers(assets['4_bg'], assets['4_fg'], { bob, tilt })`. Supports `.mp4`/`.webm` video assets, `K.lineChart`, `K.notifCard`, `K.counterNum`, `K.transitionWipe`, plus `K.meterBar`, `K.physicsScale`, `K.countRing`, `K.ctaBadges`.
- **Custom Foley SFX & Thumbnails:** place `.wav`/`.mp3` files in `sfx/<type>.wav` (or `~/.faceless-shorts/sfx/`) to override procedural SFX in `mix.py`; export cover thumbnails with `node tools/capture.mjs thumb renders/thumb.jpg`.
- **Other Arabic options:** `"ar-EG-ShakirNeural"`, `"ar-EG-SalmaNeural"` (edge-tts), or `"piper:ar_JO-kareem-medium"` (offline CPU).
- **Numbers:** digits are fine in `text`/`caps` (`*٥`); the voice says them in Egyptian (`5 ثواني` → خمس ثواني).

## 2. Visual Layout (9:16, 1080x1920, 30 fps)
- **Top Hook Banner (`y = 0..226`):** set `"banner": ["Yellow line", "White line"]` in `script.json`.
- **Stage (`y = 246..1266` or full 9:16):** use `K.drawStage(assets[k], { mode: 'full' | 'card', zoom, panX, panY, shakeX, shakeY })` for Nano Pro illustrations, layered with `K.pill`, `K.meterBar`, `K.countRing`, `K.glowBox`, `K.redX`, `K.ctaBadges`, `K.sparkleStars`, `K.shockLines`, `bigText`. Keep subtle continuous life motion (`panY: Math.sin(t * 2.2) * 5`) on multi-second holds, and trigger countdown rings `-0.08s` before `Wd('خمسة', ...)` through `Wd('واحد', ...)` so all 5 numbers pop cleanly.
- **Visual Harmony & Variable Backgrounds:** Top labels must NOT duplicate simultaneous bottom captions verbatim; use soft balanced outlines (`lineWidth: 13` + drop shadow in `captions.js`), respect top/bottom Safe Zones, and vary background lighting/mood per script (`assets/manifest.json` `bg_mood`) rather than reusing one fixed room everywhere.
- **Kinetic RTL Captions (`y = 1445`):** `captions.js` handles Arabic RTL word order, `Segoe UI` Bold (`letterSpacing: 0px`), and active spoken word bounce + yellow `*keyword` highlight directly beneath the stage with no dead gap.
- **Image registration:** `storyboard.py <proj> assets` writes `"assets": { "s01": "assets/s01.jpg", ... }` into `script.json` (so `main.js` preloads every image) plus `data/shotlist.json` (when each picture starts, its camera move). Generate 9:16 images only and draw them `mode: 'full'`; `'card'` is for a real screenshot or chart, never for a scene (a 4:3 scene leaves the lower half of the screen empty). No text inside images: the countdown, labels and CTA are drawn in code.

## 3. Dynamic Audio (`tools/mix.py`)
- `"music": "dynamic"` + `"beatDrop": <seconds>`: warm Lo-Fi pad before `beatDrop`, energetic kick + octave arp after `beatDrop`.
- Studio voice mastering is automatic (`hp 85 Hz`, 2.8 kHz presence lift, soft compression, auto-ducking).
- Extra cues: `riser` (build-up before drops), `boom` (impact hit), `bell` (twin-bell alarm), plus `whoosh`, `pop`, `slam`, `thud`, `tock`, `sparkle`, `zip`, `boing`.
