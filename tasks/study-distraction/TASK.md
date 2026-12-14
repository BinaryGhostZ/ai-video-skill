# Task: fix "study-distraction" (ليه أول ما تذاكر بتفتكر كل حاجة تانية؟) — status: DONE

Project: `~/faceless-shorts/study-distraction` (style deep-dive, voice eg-chatterbox). The rendered video looked
clean, but the user found 4 problems. Do the steps IN ORDER. Steps marked **USER** need the user's eyes or ears:
stop, ask, and wait. Never judge Egyptian pronunciation yourself, and never with Whisper (it passed every line
while 8 phrases sounded wrong to the user).

`PY` = `~/.faceless-shorts/venv-eg/Scripts/python.exe` · `SK` = this skill folder · `P` = the project folder.

## 1. Pronunciation (8 phrases the user heard wrong)
درجك · ما رديتش على صاحبك · كوباية الشاي لسه ما اتغسلتش · وما خلصتهاش · قرايتهم ·
مش إنك تخلص كل حاجة دلوقتي · وتابع قناة فكرة · تقطع على الناس قرايتهم

1. In `P/script.json`, delete the `"tts"` field from every line that contains one of these phrases: a line with
   `"tts"` skips the lexicon, so a picked spelling would never reach the voice.
2. Copy `SK/tasks/study-distraction/pron.txt` to `P/pron.txt`. If a first-column word is written differently in
   `script.json`, change that word in `P/pron.txt` to the exact script spelling.
3. `$PY SK/scripts/pron_lab.py P --batch P/pron.txt` (one folder per word in `P/review/pron_lab/<n>/`).
4. **USER:** give the user the list of `all.wav` files and their `index.md` (spelling 1, 2, 3 … each said 3 times,
   a beep between spellings). Ask for the best number per word. If none is right, ask for a new spelling or a
   rewording, add it to that word's line in `P/pron.txt`, and run step 3 again for that word only.
5. Save each choice for the whole channel: `$PY SK/scripts/pron_lab.py P --pick "<word>=<N>" --global`.
6. Write down in this file (section "Results", below) which spelling won for each word. Above all, record whether
   the JOINED negative (مارَدِّتش، مَتْغَسَلِتْش، ومَخَلَّصْتِهاش) or the separated one (ما رديتش) won: the global
   rule in `scripts/phonetics_ar.py` (FUSED_NEGATIVES) is changed based on that.

## 1b. Engine A/B (do it right after the pron_lab files, while the user is listening anyway)
`SK/scripts/py SK/scripts/voice_ab.py P --lines <the line indices with the 8 phrases>` writes `P/review/ab/all.wav`:
the same lines with eg-chatterbox (with the picks) and VoiceTut Karim / Tareq (380 h Egyptian, its own normalizer).
**USER:** ask which engine says the 8 phrases right. If a VoiceTut voice wins, set `"voice": "voicetut:<Name>"` and `"normalize_phonetics": false` (as in the A/B) in
`P/script.json` and in `SK/assets/channel.json` → `defaults.voice`, and in section 3 regenerate ALL lines
(`voice.py P`, no `--fix-lines`), not only the changed ones. Record the winner in "Results".

## 2. Ending: like / subscribe / bell
1. Append ONE new last line to `P/script.json` `lines` (keep every earlier line exactly as it is):
   `{"text": "لو الفكرة فادتك، اعمل لايك واشترك في فكرة، وفعّل الجرس.", "caps": "لو الفكرة *فادتك | اعمل *لايك | *واشترك في فكرة | وفعّل *الجرس"}`
   (the text is `publish.cta_line` in `SK/assets/channel.json`).
2. Append shot `s17` to `P/storyboard.json`: `{"id": "s17", "line": <index of the new line>, "act": "C",
   "type": "hero", "framing": "medium shot", "shows": "the Hero waves at the viewer with a warm smile, empty space
   beside him", "emotion": "warm, friendly", "move": "push"}`.
3. `$PY SK/scripts/storyboard.py P prompts`, then generate ONLY `s17` (refs: the Hero 3D ref + sheet + `s11` as the
   act C reference) into `P/assets/raw/s17.png`. If the image quota is hit, tell the user and continue with the
   other sections; finish this one later.

## 3. Voice: only the changed sentences
`SK/scripts/py SK/scripts/voice.py P --fix-lines <every line index containing a step-1 phrase>,<index of the new last line>`
(the new last line is generated; all other sentences keep their approved takes). Then `words.py`, then
`storyboard.py P check`: every picture must still sit under its words (the drawer under «درجك», the phone under
«صاحبك», the tea glass under «الشاي»).

## 4. Pictures
1. Ears: the user saw smeared/ghost ears in the animated Hero shots. `scripts/live_portrait.py` now leaves ears and
   hairline untouched. Re-run `live_portrait.py` for every Hero shot that has `_lp_` frames, plus `s17`.
2. `$PY SK/scripts/upscale.py P`, then `SK/scripts/py SK/scripts/storyboard.py P assets`.
3. In `P/src/shots.js`, remove every pill, label or ring drawn over the Hero's face or head: «خد فكرة» on his
   forehead (end of the video), «تشتّت الانتباه» on his hair (~18 s), the white ring over his eye (~10–12.5 s).
   Labels may stay only on macro shots (no person), in empty space. Add the `s17` shot for the new last line.
4. **USER:** render the sheet (`node tools/capture.mjs sheet review/all.jpg 0.5 10`), show it to the user, and
   point at the Hero's ears in the close-ups. Go on only after they say it's fine.

## 5. Render + QC
`node tools/capture.mjs video renders/study-distraction-v2.mp4`, then
`SK/scripts/py SK/scripts/qc_video.py P renders/study-distraction-v2.mp4` (pacing, sources, publish pack).
**USER:** send the MP4 to the user to listen to the 8 phrases and watch the ears.

## 6. Close the task
Fill in "Results", change `status: OPEN` to `status: DONE` in the title, and tell the user what changed.
If you can push to this repo, commit this file; if not, give the user the "Results" text to paste.

## Results
- **Engine A/B winner (`voice_ab.py` on L1,2,3,5,6,8,9,14,15):** **`eg-chatterbox`** ("#1 best by far; only word spelling/pronunciation tuning needed" over `voicetut:Karim` and `voicetut:Tareq`). Kept `"voice": "eg-chatterbox"` in both `P/script.json` and `SK/assets/channel.json`.
- **Pronunciation picks saved to `~/.faceless-shorts/pronunciation_lexicon.json`:**
  - `درجك` → `الدُّرج بتاعك`
  - `ما رديتش` → `مَرَدِّتْش` (**JOINED negative won** over separated `ما رديتش` / `ما ردّيتش`)
  - `ما اتغسلتش` → `مَتْغَسَلِتْش` (**JOINED negative won** over separated `ما اتغسلتش`)
  - `وما خلصتهاش` → `ولسه ما خلّصتهاش` (reworded with `ولسه ما` rather than fused `ومَخَلَّصْتِهاش`)
  - `بدأتها` → `بَدَئْتَها`
  - `علماء` → `عُلماء`
  - `قرايتهم` → `إرايتهم` (paired with `seed: 115, temperature: 0.55` on L8)
  - `دلوقتي` → unchanged (sounds right as written; override removed)
  - `تخلص` → unchanged (sounds right as written; override removed)
  - `قناة فكرة` → `قنات فكرة` (paired with `seed: 101, temperature: 0.55` on L14)
  - `اعمل لايك` → `دوس لايك` (also updated L15 `text`/`caps` to `لو استفدت من الفكرة، دوس لايك واشترك في فكرة، وفعّل الجرس.` with `seed: 101, temperature: 0.55`)
- **Negative rule summary for `scripts/phonetics_ar.py` (`FUSED_NEGATIVES`):** Joined/fused negatives (`مَرَدِّتْش`, `مَتْغَسَلِتْش`) **won** over separated `ما + فعل` for `eg-chatterbox` (`ما خلصتهاش` was resolved via rewording `ولسه ما خلّصتهاش`).
- **Ending CTA + Visual fixes:** Added line 15 (`s17` medium shot of Hero waving with code-drawn animated `لايك` / `اشترك في فكرة` / `الجرس` card in empty left space), re-ran `live_portrait.py` (clean ears & hairline across all 9 Hero shots), removed face/head labels (`خد فكرة`, `تشتّت الانتباه`, eye white ring on `s06`).
- **Final render:** `study-distraction-v2.mp4` (`1080x1920`, `38.76 s`, `32.91 MB`, `[QC PASS]`, uploaded to YouTube as `rJ8xpLmgheY`).
