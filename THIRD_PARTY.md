# Third-party models and code

Nothing below is shipped in this repository: `scripts/setup.sh` downloads it on your machine, and each item stays
under its own license. Check the current license on each project's page before you use it, especially on a
monetized channel.

| Used for | Project | License (as published) |
|---|---|---|
| Original engine and 6 styles | [monu564100/ai-antigravity-video-skill](https://github.com/monu564100/ai-antigravity-video-skill) | the author's terms (see that repo) |
| Egyptian voice (`eg-chatterbox`) | [AliAbdallah/egyptian-arabic-tts-chatterbox](https://huggingface.co/AliAbdallah/egyptian-arabic-tts-chatterbox) on [Chatterbox](https://github.com/resemble-ai/chatterbox) | Apache-2.0 |
| Egyptian voice (`voicetut:*`) | [voicetut-tts](https://pypi.org/project/voicetut-tts/) | Apache-2.0 (package); check its base model too |
| Face animation (`live_portrait.py`) | [KwaiVGI/LivePortrait](https://github.com/KwaiVGI/LivePortrait) | code and weights MIT, **but the InsightFace face-detection models it uses are for non-commercial research only** |
| English voices | Kokoro-82M via kokoro-onnx | Apache-2.0 / MIT |
| Word timing | Whisper via faster-whisper | MIT |
| Arabic CPU voices | edge-tts (Microsoft online service), Piper `ar_JO-kareem` | edge-tts: MIT code, the service has Microsoft's terms; Piper voice: see its model card |
| Depth (`depth_map.py`) | Depth-Anything-V2-Small | see the model card (the Small model is the permissive one; Base/Large are not) |
| Upscaling (`upscale.py`) | Real-ESRGAN x4plus via spandrel | BSD-3-Clause / MIT |
| Background removal | rembg (u2net) | MIT / Apache-2.0 |
| 3D | three.js | MIT |
| Font | Cairo (@fontsource/cairo, bundled) | SIL OFL 1.1 (`OFL-Cairo.txt`) |

**LivePortrait on a monetized channel:** skip `live_portrait.py`, or replace its InsightFace detector with a
commercially licensed one. Everything else in the pipeline works without it.
