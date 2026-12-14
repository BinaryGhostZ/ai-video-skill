---
name: ai-antigravity-video-skill
description: Make narrated faceless YouTube Shorts / TikToks / Reels locally on your computer with Free AI voice / Egyptian Chatterbox (`eg-chatterbox`), word-synced RTL/LTR captions, 2D & Three.js Cinema 3D + LivePortrait animation, GPU NVENC rendering, and strict Brand Hero Character Lock (`assets/character.json`). Supports all 7 styles (deep-dive 3D, night-file 3D, arabic-motion 2D/hybrid, inside-out, stick-story, paper-atlas, tall-tale).
---

# Faceless Shorts

> Built upon & actively extending [monu564100/ai-antigravity-video-skill](https://github.com/monu564100/ai-antigravity-video-skill) (all original core engine & design credits to `@monu564100`).

You make a finished vertical short from a topic: script, voice, word-synced captions, animated 2D/3D shots, sound and
music, rendered to MP4. Supports both pure procedural code (`$0`) AND locked Brand Hero AI visuals (`image-generator` / Nano Pro + `assets/character.json` + GPU `Depth Anything V2` + `LivePortrait`).
**Open tasks first:** after this skill is updated, read [`tasks/README.md`](tasks/README.md) and finish any task marked
`status: OPEN` before new work (its **USER** steps wait for the user).
**Channel first:** [`assets/channel.json`](assets/channel.json) holds the channel's defaults (Fekra: `deep-dive` with the
3D Hero, `eg-chatterbox`, 30-40 s, storyboard-first images) and publish defaults; use them unless the user asks otherwise.
**Hero videos** (a style whose STYLE.md says `Hero: required`): read [`assets/character.json`](assets/character.json)
first and keep ONE Hero look end-to-end (the channel's `look`; Fekra = 3D `fekra_hero_3d_ref.jpg`), anatomy shown on
the Hero, never detached mannequin/skull faces or unscripted characters. Styles marked `Hero: none` use their own cast.
`SKILL` = the folder this file is in. Projects live in `~/faceless-shorts/<short-name>/`.

| style | what it makes | length · aspect |
|---|---|---|
| **Deep Dive 3D** `deep-dive` | the flagship, Zack D. Films-like: Pixar/Octane Hero 3D scenes fused with translucent x-ray bodies, Three.js depth + neural pathways, shallow focus, or offline procedural 3D | 30-45 s · 9:16 |
| **Night File 3D** `night-file` | unsolved mysteries / true crime: dark 3D places with one light, faceless people (the subject glows red), typewriter dates, case-file inserts | 30-45 s · 9:16 |
| **Inside Out** `inside-out` | flat 2D "What happens if…?" explainer: a simple hero, x-ray cutaways, bold 1-3 word captions, punchy cuts | 25-40 s · 9:16 |
| **Stick Story** `stick-story` | "What would you do if…?" survival steps: stick people with acting eyes, flat rooms day/night, gold step cards | 30-45 s · 9:16 |
| **Paper Atlas** `paper-atlas` | history in cut paper: parchment maps, crimson routes, gold date ribbons, period figures | 30-45 s · 9:16 |
| **Tall Tale 3D** `tall-tale` | funny true stories: flat 2D cartoon people (big round heads, ink outlines) acting in a sunny 3D small-town world, camera always moving, one-word captions | 40-60 s · 9:16 |
| **Arabic Motion Pro** `arabic-motion` | Egyptian/Arabic Reels & Shorts: kinetic RTL captions, top 2-line hook banner, authentic Egyptian voice (`eg-chatterbox` + voice cloning), dynamic beat-drop audio, supports pure 2D code OR Nano Pro (`image-generator`) scenes | 30-55 s · 9:16 |

Which style: body / health / science "what happens if" → **Deep Dive 3D** (or **Inside Out** for a lighter, faster 2D
look) · creepy, unexplained, true crime, "this happened in 1971" → **Night File 3D** · survival, life hacks, "here's what
you do" → **Stick Story** · a historical event, "how X happened" → **Paper Atlas** · a funny or clever true story, a con, a loophole, "this guy did X" → **Tall Tale 3D** · **Egyptian / Arabic Reels, psychology/self-improvement, or Nano Pro hybrid visuals → `arabic-motion`** (or use `"voice": "eg-chatterbox"` with any style!). If it isn't obvious, ask once.

Each style = `styles/<style>/style-sheet.png` (the look in one image, drawn by the style's own code) + `STYLE.md` (the rules + the engine manual) +
`example/` (a complete project that renders as-is). **Read the style's STYLE.md in full before planning.**

## 0. First use on a computer
`bash SKILL/scripts/setup.sh` until it prints **All set** (checks Node 22+, ffmpeg, Chrome; builds `~/.faceless-shorts/venv`;
downloads the Kokoro voice ~340 MB and Whisper small.en + small). Egyptian voice, depth, LivePortrait and upscaling need an
NVIDIA card: `bash SKILL/scripts/setup.sh --gpu` builds `venv-eg` / `venv-vt` (CUDA 12.8 PyTorch, RTX 50xx ok) and
fetches LivePortrait (~10 GB). Install anything missing the free, official way, and ask
before anything that needs a password. Then `bash SKILL/scripts/selftest.sh` must print **SELFTEST PASSED**: open the
contact sheet and clip it names and look at them.

## 1. Intake (ONE message, defaults filled in)
If any videos have been analysed (`analytics.py --report`), glance at it first. Ask only what's unknown, all at once: topic (or "you pick 3 ideas"), a link to a short whose format they like (optional),
length (default from `assets/channel.json`, else ~30 s), voice (`SKILL/scripts/py SKILL/scripts/voice.py --list`; default from channel.json, else `am_michael`), voiceover mode:
**AI voice** (default) · **their own recording** (they record after seeing the script; `words.py --audio`) ·
**captions-only** (no voice yet; `estimate.py`), music (built-in bed · none · their own royalty-free file), end line / handle.
"Just go" = the defaults.

## 2. The plan (ONE screen, then wait)
Show: title · the full narration, one line per cut, with its caption chunks (`WHAT IF *YOU | SWALLOW *GUM?`) · the shot list,
one line each (what we see, what moves, which word it lands on) · new components you'll add to the kit, if any · facts and
their sources. Ask **"Build it?"** and wait.

**Script rules.** Write it the way a person actually talks to a friend: full, flowing sentences with connecting words
("Well,", "where", "but", "so", "which means"), not a list of short caption-like statements. ~90-110 words for 35 s.
**A line is a CUT, not a sentence**: split each sentence into 1-3 lines at natural pauses (commas, "and", "where"), so
the picture changes every 1.5-3.5 s while the voice keeps flowing (voice.py speaks each whole sentence in one pass).
Shape: hook question, then escalation, a myth or surprise, a twist ("but if you…"), a punchy last line that loops.
Write numbers as they're said ("seven"). Read it out loud in your head: if it sounds like captions, rewrite it.
Original writing only: take a format you like, never another creator's script or shots. Every fact is checked against a
reliable source (list them in `script.json` "sources"). Health topics: accurate, no gore, no scary misinformation.

**Ending:** after the payoff, the channel's CTA (`assets/channel.json` → `publish.cta_line`, Fekra: «لو الفكرة فادتك،
اعمل لايك واشترك في فكرة، وفعّل الجرس.») as its OWN last line (about 3 s) with its own shot; never squeeze it into
the payoff line.
**Nothing on the Hero's face:** no pills, labels, rings or glows over the face or head in Hero shots (they read as a
stamp on him). Labels go on macro shots only, in empty space; the caption already carries the words.

**Frame 0 is the hook and the feed preview:** no fade from black (the styles start fully composed), shot 1 readable
on its own. A thin progress bar runs along the top in deep-dive / arabic-motion (`"progressBar": false` to hide,
`"progressColor"` to change). Keep faces, key objects and labels out of the YouTube UI zones (top 150 px, bottom
350 px, right 150 px at 1080x1920): `storyboard.py assets` draws them in red on `review/keyframes.jpg`.
**Optional pause-question beat:** one short line before the fix («تفتكر إيه الحل؟ فكّر ثانيتين.») over a `graphic`
question card drawn in code; drives comments and rewatches. Not in every video.

**The first 2 seconds decide the video.** Line 0 is the hook (a question or claim under ~2 s) and shot 1 is the
strongest picture: no logo, title card or slow fade before it. The last line hands back to the first so the loop
replays. Aim for 30-40 s: shorter scripts hold a larger share of viewers.

**AI-image videos (Hero scenes): storyboard BEFORE any image** (`scripts/storyboard.py`, format at the top of the
file, example in `assets/storyboard.example.json`). Each shot is written FOR the words under it: a "hand gets burned"
line shows a hand, not a brain. Rules the tool enforces or prints:
- a new picture every 2-3.5 s (hard limit 5 s): a long line gets a second shot on a word (`"word"`), or a `crop`
  (a close-up cut from an earlier image, no extra generation);
- 2-4 acts (e.g. hook / explain / fix), ONE light per act, and few act changes: images are colour-matched to the
  first image of their act, so cuts inside an act feel like one place;
- ONE look for the whole channel (Fekra: `"style": "3d"`); vertical 9:16 only; never text inside an image (all text
  is drawn in code, in the channel font);
- every image gets the Hero reference (+ the character sheet) and, after the act's first image, that image as the
  light/colour reference.
In the plan, show the storyboard table (`storyboard.py <proj> check`: shot, time, hold, words under it, picture).

## 3. Build
1. `bash SKILL/scripts/new_video.sh <style> <short-name>` copies the example into `~/faceless-shorts/<short-name>/`.
2. Write `script.json` (lines + caps + gaps; see STYLE.md).
3. Timing: `SKILL/scripts/py SKILL/scripts/voice.py <proj>` then `SKILL/scripts/py SKILL/scripts/words.py <proj>`
   (own recording: `words.py <proj> --audio their.m4a`; captions-only: `estimate.py <proj>`).
   AI-image videos, then (PY = `~/.faceless-shorts/venv-eg/Scripts/python.exe`, `bin/python` on Linux/macOS):
   a. `scripts/py scripts/storyboard.py <proj> check` (real timings now) → fix until `[OK]`;
   b. `storyboard.py <proj> prompts` → generate the images IN ORDER from `assets/prompts.md` with the listed
      references, save each to `assets/raw/<id>.png` (a character sheet first, if the file asks for one);
   c. `$PY scripts/upscale.py <proj>` (GPU Real-ESRGAN: small images and crop parents become sharp);
   d. `storyboard.py <proj> assets` → `assets/<id>.jpg` (1080x1920, colour-matched per act), `data/shotlist.json`,
      `review/keyframes.jpg`. LOOK at the sheet with the user: same Hero everywhere, same light along each row.
      Regenerate any outlier (same prompt + references) before LivePortrait/depth; keep its prompt in prompts.json.
4. Rewrite `src/shots.js`: one shot per line (or two for long lines), each placed with `cut(i)` and its key moments on
   words with `Wd('word', line)`. Reuse the kit (`src/core/kit.js`); add new components there, in the style's look.
   AI-image videos: one `add()` per `data/shotlist.json` entry (`at`, asset key = shot id, camera `move`), so the
   picture changes exactly where the storyboard says.
5. In the project: `node tools/capture.mjs check` (must say CHECK OK) → `node tools/capture.mjs cues` →
   `SKILL/scripts/py SKILL/scripts/sfx_plan.py .` (sound plan; USER approves, see Sound effects below) →
   `SKILL/scripts/py tools/mix.py .` (read its audibility table) → QA (section 4) → `node tools/capture.mjs video renders/<name>.mp4`.
   Iterating on one shot: `node tools/capture.mjs frames review/f "4.2,4.6"` and look.

## 4. QA: never show a frame you haven't looked at
`node tools/capture.mjs sheet review/all.jpg 0.5 10` (a frame every 0.5 s, time-stamped) and read the whole sheet, then key
frames full size. For every frame ask:
- **Does it make sense?** One visual mode per shot: if the body is x-ray, ALL of it is x-ray (no shirt sleeves on an x-ray
  body). Props move with whatever holds them (gum stays in the hand until the hand reaches the mouth). Nothing appears before
  its cause.
- **Does it match the narration at that moment?** The picture changes just before its line; reveals land on their word.
- **Is anything colliding?** Moving things never cross labels, pills, the caption zone (y 1250-1550) or each other by accident.
- **Captions:** 1-3 words, exactly one yellow word, spelled right, on the word being said, readable on a phone.
- **Style sheet:** only the palette, flat shapes, x-ray views in cyan, danger in red.
- **Sound:** voice clear over the music; effects soft (no harsh ticks or beeps). The final encode normalizes to -14 LUFS
  (two-pass loudnorm in `capture.mjs`; `LUFS=-16` or `LUFS=off` to change), so every video plays equally loud.
- **Text:** Arabic text uses the bundled Cairo font (`fonts/cairo-*.woff2`, OFL) on every machine, not a system font.
- **Facts:** `qc_video.py` fails unless `script.json` "sources" has at least one link or DOI and no placeholder.
- **Pacing:** `scripts/py scripts/qc_video.py <proj> renders/<name>.mp4` measures how long each picture really stays
  (hard cuts in the MP4): fails above 5 s, warns above 3.5 s; also fails on landscape source images.
Fix, re-render the sheet, re-check. Tell the user what you caught and fixed.

## 5. Deliver
Open or preview the rendered MP4 for the user (using the host editor/OS file opener or browser preview). Also provide: a share copy if > 35 MB (`ffmpeg -i in.mp4 -c:v libx264 -crf 21 -preset slow -c:a aac -b:a 160k -movflags +faststart share.mp4`), the best cover frame (`capture.mjs frames`), a title, a caption and 5-8 hashtags.
For own-recording mode, also give them the script with each line's timing to read against. Offer one round of precise changes
and re-render only what changed.

## 5b. Publish to YouTube (optional, only when the user asks to upload)
Works with whatever integration is active in your environment (Zapier MCP / YouTube CLI / YouTube Data API). Always confirm **title**, **visibility** (`private` / `unlisted` / `public`), and **category** with the user before uploading. If using a cloud action that requires a public URL (e.g. Zapier), host temporarily (`litterbox.catbox.moe` 1 h expiry or `uguu.se`), verify `curl -sSI <url>` returns 200/206 video content-type, warn the user it's a temporary public link, and return `https://www.youtube.com/watch?v=<id>`. Vertical videos ≤ 60 s become YouTube Shorts automatically.

## 5c. Learn from what viewers did (after a video has been up 2-3 days)
`scripts/py scripts/analytics.py <proj> --video <youtube id>` (ids: `--list`; one-time Google setup at the top of the
file) maps YouTube's retention curve onto the video's shots: share of viewers still there at 3 s (the hook score),
average % watched, and the shots where people left fastest → `renders/analytics.md`. Before planning a new video, run
`analytics.py --report` (every analysed video, best first) and use it: copy the hook shapes that held, and don't
repeat the kind of shot or line that lost people. Read-only access; never upload or change anything from here.

## Adding a new style (when the user asks)
Make `styles/<new-style>/` with `style-sheet.png`, `STYLE.md` (same sections as Inside Out: look rules, palette, format,
engine/kit map, components, shot anatomy, cue types, QA pitfalls) and a complete `example/`. Copy Inside Out's
`tools/`, `index.html`, `src/main.js`, `src/core/{lib,timing,captions}.js`, then build the new look's kit and shots. The
shared scripts (voice, words, estimate, new_video, selftest) work unchanged. Add a row to the table above and run
`selftest.sh` until every style passes.

## 3D styles (Deep Dive, Night File, Tall Tale)
They render real 3D with three.js in headless Chrome. With a graphics card it's fast and full quality. Without one
(a laptop without GPU acceleration, a cloud sandbox) render with `SOFTWARE_GL=1 QS='&res=0.6&aa=0&shadow=1024'
FPS=24` in front of `node tools/capture.mjs ...` (≈2 s per frame; tell the user the render time up front, run it in the
background, and QA with `sheet review/all.jpg 1 10` first). Their STYLE.md files list the 3D API.

## AI Video Studio Architecture (6 Hard Rules + 7 Agents)
### Hard Rules (Always Enforced)
1. **Brand Hero Identity Lock (`assets/character.json`, Hero videos only):** Lock ONE consistent Hero style (the channel's `look` in `assets/channel.json`; Fekra = 3D `fekra_hero_3d_ref.jpg`) end-to-end; connect anatomical/scientific overlays directly onto the Hero and reserve detached macro visuals for brief explanatory beats (`<3.5 s`).
2. **Script-Only Secondary Characters:** Never inject unscripted background people/strangers; secondary characters appear ONLY when named explicitly in `script.lines`.
3. **Single Primary Voice + Local Assets:** Keep `"voice": "eg-chatterbox"` (or explicit `"clone:<name>"` / `"voicetut:Tareq"`) and fixed local libraries (`~/.faceless-shorts/sfx/`, `bg_library/`, `music`), saving newly approved assets once without random per-video web downloads.
4. **Egyptian Pronunciation (`scripts/phonetics_ar.py` + `assets/pronunciation_lexicon.json`):** numbers are spoken in Egyptian automatically (`5 ثواني` → خمس ثواني, `70%` → سبعين في المية, `5-4-3-2-1` → countdown), `..`/`...` become commas (mid-line dots are sentence ENDS to Chatterbox), and the lexicon fixes known words. A wrong word is fixed ONCE with `pron_lab.py` and saved to the lexicon (see "Fixing a mispronounced word"), not by re-rolling seeds or hand-writing `tts` for every line.
5. **Visual Harmony, Pose Variety & Safe Zones (No Duplication/Clutter):** Top pills/labels (`y <= 340`) must NEVER repeat the exact simultaneous bottom caption (`y >= 1420`) and shots must use **at most 1 concise plain-language badge** (zero stacked CTA buttons over outro captions); vary Hero poses/angles across beats (never reuse the same Hero keyframe repeatedly without real camera/pose variety), and keep audio outro silence `<= 0.25 s` (`egyptian_tts.py`).
6. **Variable Script-Driven Backgrounds:** Never force one static backdrop across videos — match background mood, lighting, and palette per shot to the script's emotion while caching successful scenes in `assets/manifest.json` + `~/.faceless-shorts/bg_library/` for reuse.

### Studio Agent Roles
- **Research Agent:** Summarize scientific/psychological facts & sources cleanly into `script.sources`.
- **Director Agent:** Split script into beat-synced shots tagged `[Hero]`, `[Hero+Anatomy Overlay]`, `[Anatomy/Neural Macro]`, `[Environment]`, `[Infographic]`, `[Transition]`, obeying Rules 1, 2, and 6.
- **Image / Video Generation (RTX 5060 Ti 16 GB Sequential VRAM):** Generate Nano Pro keyframes + run GPU stages sequentially with VRAM cleanup (`layer_split.py` -> `live_portrait.py` -> `depth_map.py`) and record hashes/moods via `asset_manifest.py`.
- **Voice Director:** Run `phonetics_ar.py` (`pronunciation_lexicon.json`), `voice.py --spot-check` for new terms, `voice.py` (`--fix-lines`), `words.py` (Whisper `small`), `qa_audio.py`, and `mix.py` (local Foley + auto-ducking).
- **Editor:** Assemble shots, `depth3d.js` / `kit.js` camera motion, soft-stroked RTL captions, Safe-Zone pills, and NVENC GPU encoding (`capture.mjs`).
- **QA Agent:** Enforce `capture.mjs check`, direct audio listening, `qa_audio.py`, and `qc_video.py` (blank frames, Hero `character_ref`, unscripted characters, label-vs-caption duplication, 1080x1920 <35 MB).
- **Publishing Agent:** Export 3 viral title hooks, caption/hashtags, reviewed script, sources, and playlist in `renders/publish.md` (no upload without explicit user approval).

## Arabic & Egyptian Reels (`arabic-motion` + All 7 Styles RTL) & GPU Tools
- **Brand Hero Character Identity Lock (`assets/character.json` — every `Hero: required` style):** Never substitute generic clay mannequins (`Human`), stickmen, or detached blank skeletons/heads for protagonist scenes. Always lock to [`assets/character.json`](assets/character.json) + the reference image for the channel's look (Fekra 3D: [`assets/fekra_hero_3d_ref.jpg`](assets/fekra_hero_3d_ref.jpg)) (`#188688` teal hoodie, tousled dark wavy hair, freckles, navy joggers, teal-accent white sneakers) as the reference across `image-generator` / Nano Pro prompts. For brain/heart/nerve anatomy in 2D or 3D, prefer **Anatomical Overlays fused onto the Hero** (showing translucent glowing brain/ribcage INSIDE the Hero's silhouette); detached anatomical closeups are allowed ONLY for brief macro zooms (`<3.5 s`). Secondary characters appear ONLY if explicitly named in `script.lines`.
- **Scene Classification & Asset Memory:** Every planned shot uses one tag: `[Hero]`, `[Hero+Anatomy Overlay]`, `[Anatomy/Neural Macro]`, `[Environment]`, `[Infographic]`, or `[Transition]`. Run `scripts/py scripts/asset_manifest.py <project>` to record each generated asset (`source_prompt`, `character_ref`, `scene_type`, `_fg`/`_bg`/`_depth`/`_lp`, `sha256`) in `assets/manifest.json` so scenes can be targeted/edited without regenerating everything.
- **Cinema 3D & LivePortrait Pipeline (RTX 5060 Ti Sequential VRAM):** Run heavy GPU models one stage at a time (`layer_split.py` -> `live_portrait.py` -> `depth_map.py` -> `voice.py` -> `capture.mjs` NVENC). Note: `styles/deep-dive/example/src/core/depth3d.js` uses GPU Depth-Anything-V2 displacement + Fresnel Rim/Key normals + Three.js `TubeGeometry` neural axons (not auto `.glb` mesh reconstruction).
- **Voice & Phonetics (Authentic Egyptian Default):** Always use `"voice": "eg-chatterbox"` (`AliAbdallah/egyptian-arabic-tts-chatterbox`) with `"speed": 1.0`, `"temperature": 0.45–0.55`, and `"keep_silence": 0.11` (optional secondary engine `voicetut:Tareq` / `voicetut:Karim` also supported). Never exceed `speed: 1.05`. Override per-line `"exaggeration"` (`0.48` calm vs `0.68–0.75` hook/countdown), `"seed"`, or `"tts"` (speech spelling distinct from caption `"text"`). `phonetics_ar.py` normalizes numbers, pause marks and lexicon words before synthesis (only the sentence's FIRST line's exaggeration/seed/temperature apply to the whole sentence); for crisp `ق` in channel calls-to-action use `"قناتنا"` or `"صفحة"` (since isolated `"قناة"` drops initial `ق` in dialect Chatterbox).
- **Voice Cloning & Single-Line Fixing + Mandatory QA Gate:** register a 10–15 s recording via `scripts/py scripts/save_voice.py <audio> <name>` and reference `"voice": "clone:<name>"`. NEVER proceed to rendering without running `scripts/py scripts/words.py <project>` AND `scripts/py scripts/qa_audio.py <project>` (plus listening directly to `data/narration.wav` for colloquial Arabic nuances). When a line sounds rushed or slurred, `scripts/py scripts/voice.py <project> --fix-lines <indices>` gives the SENTENCE holding it a new take (`--seed-offset N` for another) and keeps every other sentence untouched. A word that's wrong in every take is a lexicon job (`pron_lab.py`), not a seed job. (`egyptian_tts.py` automatically stretches spelled Arabic countdowns to `0.88x` so numbers never rush).
- **2.5D Parallax & Motion Kit:** `scripts/py scripts/layer_split.py <project> --keys <k>` splits clean scenes into `<k>_bg` + `<k>_fg` via `rembg`, rendered independently via `K.drawLayers(assets['4_bg'], assets['4_fg'], { bob, tilt, zoom })`. `kit.js` also provides `drawStage` (images or `.mp4/.webm` video clips), `meterBar`, `physicsScale`, `lineChart`, `notifCard`, `counterNum`, `countRing`, `glowBox`, `ctaBadges`, `transitionWipe`, and `CAP.y = 1445`. All 7 styles support Arabic RTL captions natively in `captions.js` / `kit.js`.
- **Dynamic Audio & Foley SFX:** `"music": "dynamic"` + `"beatDrop": <seconds>` shifts from Lo-Fi pad to energetic drop. Supports `bell`, `crack`, `pop_bubble`, `ding`, `count` (`{ pitch: 0.92..1.44 }`), `riser`, `boom`, `slam`, `pop`, plus optional real Foley `.wav/.mp3` overrides in `sfx/<type>.wav` or `~/.faceless-shorts/sfx/<type>.wav`.
- **Automated QC & Publishing Pack (Before Delivery):** In addition to `qa_audio.py` (which now catches Whisper word-level drops, TTS stutters, and EOS tail hallucinations) and `capture.mjs check`, run `scripts/py scripts/qc_video.py <project> renders/<out>.mp4` to check empty/black frames, shot coverage, video stream specs/size (`<35 MB`), and automatically export `renders/publish.md` (3 title ideas, YouTube/Reels description + hashtags, reviewed voiceover script, and playlist suggestion).
- **Before the first voice take:** if the project has a `pron.txt` (the script writer lists risky words there), run
  `$PY scripts/pron_lab.py <proj> --batch <proj>/pron.txt`, let the USER pick by ear, save with `--pick ... --global`,
  and only then run `voice.py`. Words already in the lexicon are skipped by the writer.
- **Voice cache:** `eg-chatterbox` caches every sentence in `data/tts_cache/` by its spoken text, settings and seed,
  so after a lexicon pick or a script edit a plain `voice.py <proj>` regenerates ONLY the sentences that changed and
  keeps every approved take. `--fix-lines` always makes a new take.
- **Fixing a mispronounced word** (venv-eg python, `PY=~/.faceless-shorts/venv-eg/Scripts/python.exe`):
  1. `$PY scripts/pron_lab.py <proj> "الكلمة" "تهجئة٢" "تهجئة٣"` speaks the word's real script line with each spelling × 3 seeds into `review/pron_lab/<n>/all.wav` (order in `index.md`). Let the USER listen and choose; Whisper can't judge Egyptian accent.
  2. `$PY scripts/pron_lab.py <proj> --pick "الكلمة=N"` saves it to the project lexicon (`--global` = every video).
  3. Spelling tips that work with this model: change the letters (`قنات`, `ءناة`), add shadda/sukun on the one hard letter, add a comma before a foreign name. Avoid full MSA tashkeel and case endings (`الوَجَعِ`): the Egyptian fine-tune changed the transformer but kept the base character embeddings, so heavy tashkeel is input the fine-tune may rarely have seen and can pull the reading toward MSA: compare it against the plain spelling in `pron_lab.py` before keeping it.
  4. Lexicon entries change HOW a word is said, never WHICH word (no synonyms: `قاعدة` also means "sitting"); a meaning-changing rewrite goes in that line's `"tts"`. A line with `"tts"` skips the lexicon, so drop hand-written `tts` once its words are in the lexicon.
- **Sound effects library (deep-dive, arabic-motion):** one shared library, `~/.faceless-shorts/sfx/` + `catalog.json`, that grows with every video.
  1. Add a real sound once: `$PY scripts/sfx_lib.py add file.wav --type whoosh --id whoosh-air-soft --source "<site>" --license "<license>"` (trimmed and level-matched on the way in; only sounds you may use commercially). `scan` registers loose `<type>.wav` files already there; `list` shows the library and which videos used each clip. Name ids by what the sound is, not by the video.
  2. Per video: after `capture.mjs cues`, `$PY scripts/sfx_plan.py <proj>` writes `data/sfx_plan.json` and prints every cue with the word under it and the sound it will use (several clips of one type rotate; types with no clip use the built-in sound). **USER gate:** they approve or edit it: `"off": true`, `"gain_db": 3`, `"sfx": "<id>"` or `"procedural"`, or move `"t"` into a pause. Effects that land on every word read as noise: a few that mark the turns beat many.
  3. `mix.py` follows the plan (warns if the shots changed after it) and prints how much each cue lifts the mix: `NOT HEARD` (< +1 dB) means raise it, move it into a pause, or cut it; a story beat (slam, boom, heartbeat) should show at least about +4 dB.
  Project-only sounds still work: `sfx/<type>.wav` or `sfx/<id>.wav` in the project.

## Never
In a Hero video, swap the locked Hero with blank mannequins/strangers or invent unscripted secondary characters; mix 2D flat drawings with 3D Pixar renders inside the same video or across one channel; generate images before the storyboard passes, put text inside a generated image, or use a landscape image in a 9:16 video; spend the user's money or credits; upload to YouTube or any host without the user asking and confirming; copy another creator's script, shots or frames;
overwrite a user's project without asking; ship a frame or audio line you haven't checked via QA.
