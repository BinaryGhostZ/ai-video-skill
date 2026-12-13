# AI Video Skill (Universal — Works with Any AI Model)

> **Built on & Extending:** [monu564100/ai-antigravity-video-skill](https://github.com/monu564100/ai-antigravity-video-skill)  
> Full credit for the original engine, core 6 visual styles, and foundational architecture belongs to [@monu564100](https://github.com/monu564100). We are actively developing and extending their project here with Egyptian/Arabic RTL & voice cloning (`eg-chatterbox`), Cinema 3D Depth Engine (`depth3d.js` + `Depth-Anything-V2`), GPU NVENC encoding, and universal AI agent compatibility.

Narrated faceless shorts (YouTube Shorts, TikTok, Reels) made in code on your own computer: script, AI voice, word-synced kinetic captions, 2D/3D animation, sound effects, dynamic music, and GPU-accelerated MP4 rendering. Works across **Antigravity, Claude Code, OpenAI Codex, Cursor, Gemini CLI, and Windsurf**.

## Styles (`styles/<style>/` — All 7 Support English & Arabic RTL Captions + NVIDIA NVENC)
1. **Arabic Motion Pro (`arabic-motion`)**: Egyptian & Arabic Reels/Shorts with kinetic RTL captions, top 2-line hook banner, authentic Egyptian voice (`eg-chatterbox` + `phonetics_ar` + `save_voice` zero-shot cloning + `--fix-lines`), 2.5D layered parallax (`layer_split.py`), dynamic beat-drop audio + custom Foley SFX, and support for pure 2D code, `.mp4` clips, OR `9:16`/`4:3` AI illustrations.
2. **Deep Dive 3D (`deep-dive`)**: Zack D. Films-like 3D "What happens if…?" explainers (Three.js).
3. **Night File 3D (`night-file`)**: Unsolved mysteries and true crime in dark 3D rooms.
4. **Inside Out (`inside-out`)**: Flat 2D x-ray explainers.
5. **Stick Story (`stick-story`)**: Stick-figure survival steps.
6. **Paper Atlas (`paper-atlas`)**: History in cut paper and maps.
7. **Tall Tale 3D (`tall-tale`)**: Funny true stories, 2D cartoon people in a sunny 3D world.

## Install for Any AI Agent / Model
- **Antigravity:**
  ```bash
  git clone https://github.com/BinaryGhostZ/ai-video-skill.git ~/.gemini/config/skills/ai-video-skill
  ```
- **Claude Code:**
  ```bash
  git clone https://github.com/BinaryGhostZ/ai-video-skill.git ~/.claude/skills/ai-video-skill
  ```
- **OpenAI Codex / Universal `.agents`:**
  ```bash
  git clone https://github.com/BinaryGhostZ/ai-video-skill.git ~/.agents/skills/ai-video-skill
  ```
- **Cursor / Any Workspace:** clone into `.agents/skills/ai-video-skill` inside your project; [`AGENTS.md`](./AGENTS.md), [`CLAUDE.md`](./CLAUDE.md), and [`SKILL.md`](./SKILL.md) are discovered automatically.

## Setup (run in Git Bash on Windows, or bash on macOS/Linux)
1. Core setup (Node 22+, ffmpeg, Chrome, Python 3.10+, Kokoro + Whisper):
   ```bash
   bash scripts/setup.sh
   ```
2. Optional Arabic voices + GPU Egyptian TTS (`eg-chatterbox`, requires NVIDIA CUDA GPU for fast generation):
   ```bash
   bash scripts/setup.sh --arabic
   ```
3. Verify every style end-to-end:
   ```bash
   bash scripts/selftest.sh
   ```

## Prompt Examples
- `"اعمل فيديو عربي بستايل arabic-motion بصوت eg-chatterbox وموسيقى dynamic عن: [الموضوع]"`
- `"Make a Deep Dive 3D short: what happens if you crack your knuckles?"`

## Credits & Upstream
- **Original Author & Repository:** [@monu564100](https://github.com/monu564100) — [monu564100/ai-antigravity-video-skill](https://github.com/monu564100/ai-antigravity-video-skill)
- This repo actively develops and expands on the upstream project while preserving full credit to its creator.
