# AI Video Skill (Universal Agent Entry)

**First, after every update of this skill:** read [`tasks/README.md`](./tasks/README.md) and do any task marked
`status: OPEN` (steps marked **USER** wait for the user).

When the user asks to create a narrated YouTube Short, TikTok, or Reel (in English or Egyptian/Arabic), read and follow [`SKILL.md`](./SKILL.md) in full before writing any project files.

- For **Arabic / Egyptian Reels**: read [`styles/arabic-motion/STYLE.md`](./styles/arabic-motion/STYLE.md) and use `"voice": "eg-chatterbox"` (or `edge-tts` / `piper`) with `speed: 1.0`.
- For **English 3D / 2D explainers**: read the chosen style's `styles/<style>/STYLE.md`.
- Always run `node tools/capture.mjs check` and visually inspect the contact sheet (`review/all.jpg`) before rendering the final MP4.
