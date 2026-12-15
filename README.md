# Arabic Shorts Studio

استوديو بيعمل فيديوهات Shorts وTikTok وReels كاملة بالكود على جهازك، بصوت مصري: السكربت، والصوت، والكابشن المتزامن
مع الكلام، والأنيميشن 2D/3D، والمؤثرات والموسيقى، لحد ملف MP4 جاهز للرفع. بيشتغل كـ skill مع Claude Code وCodex
وCursor وGemini CLI وAntigravity.

> **مبني على:** [monu564100/ai-antigravity-video-skill](https://github.com/monu564100/ai-antigravity-video-skill).
> المحرك الأساسي و6 ستايلات من الأصل، وكل الشكر لصاحبه [@monu564100](https://github.com/monu564100).

**English summary:** a coding-agent skill that makes faceless vertical shorts locally: script → voice (Egyptian
Arabic or English) → Whisper word timing → storyboard → animated 2D/3D shots in the browser → sound → MP4. Arabic RTL
captions, Egyptian TTS, AI-image storyboards with a locked Hero, YouTube retention analytics.

## اللي بيعمله

- **صوت مصري:** موديل Chatterbox متدرب على اللهجة المصرية (أو VoiceTut)، وقاموس نطق، وأداة `pron_lab.py` بتسمعك
  كذا طريقة لنطق الكلمة الصعبة في جملتها الحقيقية وتختار بودنك. الأرقام بتتكتب زي ما بتتقال بالمصري.
- **صورة متناسقة مع الكلام:** `storyboard.py` بيخطط لقطة لكل جملة قبل توليد أي صورة (صورة جديدة كل 2 لـ 3.5 ثانية،
  إضاءة واحدة لكل جزء، شخصية بطل ثابتة)، وبيظبط ألوان الصور على بعض وبيرسم حدود واجهة يوتيوب.
- **7 ستايلات:** `arabic-motion` (كابشن عربي متحرك)، `deep-dive` (شرح 3D)، `night-file` (غموض)، `inside-out`
  (أشعة 2D)، `stick-story`، `paper-atlas` (تاريخ بالورق)، `tall-tale` (قصص كوميدية).
- **مؤثرات صوتية:** مكتبة واحدة بتكبر مع كل فيديو، وخطة مؤثرات لكل فيديو توافق عليها قبل الـ mix، وقياس بالأرقام إن
  كل مؤثر مسموع تحت الصوت.
- **فحص قبل الرفع:** سرعة القطعات، ومقاس الصور، والمصادر، وعلو الصوت (−14 LUFS)، وبعد النشر `analytics.py` بيقولك
  الناس بتقفل الفيديو عند أنهي لقطة.

## المطلوب

- Node.js 22+، وffmpeg، وGoogle Chrome، وPython 3.10+.
- **من غير كرت شاشة:** كل الستايلات شغالة، بصوت Kokoro (إنجليزي) أو edge-tts وpiper (عربي).
- **الصوت المصري وتحريك الوش وتكبير الصور:** كرت NVIDIA. متجرب على RTX 5060 Ti 16 GB.
- صور الـ AI بتتعمل برّه (أي مولّد صور بيقبل صورة مرجعية)، والـ skill بيكتبلك الـ prompts.

## التثبيت

```bash
# Claude Code (أو حطه في .agents/skills/ لأي agent تاني)
git clone https://github.com/BinaryGhostZ/arabic-shorts-studio.git ~/.claude/skills/arabic-shorts-studio
cd ~/.claude/skills/arabic-shorts-studio
bash scripts/setup.sh            # الأساس (على ويندوز من Git Bash)
bash scripts/setup.sh --arabic   # أصوات عربي على المعالج
bash scripts/setup.sh --gpu      # الصوت المصري + LivePortrait + التكبير (حوالي 10 جيجا)
bash scripts/selftest.sh         # بيعمل فيديو تجريبي من كل ستايل
```

## أول فيديو

1. املا `assets/channel.json` (اسم قناتك، والستايل، والجملة اللي في آخر الفيديو) و`assets/character.json` (شكل
   البطل) لو هتستخدم بطل ثابت.
2. قول للـ agent: «اعمل فيديو بستايل deep-dive بصوت eg-chatterbox عن: ليه بنأجل الحاجات المهمة؟»
3. لو بتكتب السكربتات بـ AI تاني، اديله [`assets/ideas-ai-brief.md`](assets/ideas-ai-brief.md) وهو يطلعلك
   `script.json` و`storyboard.json` جاهزين.

الطريقة كاملة خطوة بخطوة في [`SKILL.md`](SKILL.md).

## الرخص

كود الريبو ده تحت [MIT](LICENSE). الموديلات اللي بتتنزل وقت التثبيت ليها رخصها الخاصة، وفيه منها ممنوع في الاستخدام
التجاري: اقرا [`THIRD_PARTY.md`](THIRD_PARTY.md) قبل ما تستخدمه على قناة بتكسب فلوس.
