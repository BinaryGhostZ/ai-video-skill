"""Egyptian Arabic phonetic normalizer for TTS engines (especially AliAbdallah/egyptian-arabic-tts-chatterbox).

Transforms spoken synthesis text while leaving display captions (`script.lines[i].text` & `.caps`) untouched.
Supports layered JSON custom dictionaries in priority order:
  1. <skill>/assets/pronunciation_lexicon.json (curated channel defaults)
  2. ~/.faceless-shorts/pronunciation_lexicon.json (and legacy phonetics.json)
  3. <project>/pronunciation_lexicon.json (and legacy phonetics.json, when `project_dir` is supplied)
  4. inline `extra_map` from script.json["phonetics"]
"""
import json
import os
import re
from pathlib import Path

SKILL_LEXICON = Path(__file__).resolve().parent.parent / 'assets' / 'pronunciation_lexicon.json'

# Fused negative forms that Chatterbox frequently swallows when written attached
FUSED_NEGATIVES = [
    (r'(?<!\S)متستناش(?!\S)', 'ما تستناش'),
    (r'(?<!\S)متعملش(?!\S)', 'ما تعملش'),
    (r'(?<!\S)متنساش(?!\S)', 'ما تنساش'),
    (r'(?<!\S)متروحش(?!\S)', 'ما تروحش'),
    (r'(?<!\S)متخافش(?!\S)', 'ما تخافش'),
    (r'(?<!\S)متقفش(?!\S)', 'ما تقفش'),
    (r'(?<!\S)مبيحصلش(?!\S)', 'ما بيحصلش'),
    (r'(?<!\S)مبتنفذوش(?!\S)', 'ما بتنفّذوش'),
    (r'(?<!\S)مبتمشيش(?!\S)', 'ما بتمشيش'),
    (r'(?<!\S)محدش(?!\S)', 'ما حدّش'),
    (r'(?<!\S)مفيش(?!\S)', 'ما فيش'),
]

# Ambiguous words needing explicit shadda / harakat or clearer Egyptian spelling
SHADDA_FIXES = [
    (r'(?<!\S)هتنفذ(?!\S)', 'هتنفّذ'),
    (r'(?<!\S)تنفذ(?!\S)', 'تنفّذ'),
    (r'(?<!\S)ينفذ(?!\S)', 'ينفّذ'),
    (r'(?<!\S)نفذ(?!\S)', 'نفّذ'),
    (r'(?<!\S)تتحمس(?!\S)', 'تتحمّس'),
    (r'(?<!\S)متحمس(?!\S)', 'متحمّس'),
    (r'(?<!\S)مكسل(?!\S)', 'مكسّل'),
    (r'(?<!\S)تبطل(?!\S)', 'تبطّل'),
    (r'(?<!\S)هتهدي(?!\S)', 'هتهدّي'),
    (r'(?<!\S)تهدي(?!\S)', 'تهدّي'),
    (r'(?<!\S)الجيم(?!\S)', 'التمرين'),
    (r'(?<!\S)الجد(?!\S)', 'الجَدّ'),
    (r'(?<!\S)قاعدة(?!\S)', 'قانون'),
    (r'(?<!\S)بتتلسع(?!\S)', 'بِتِتْلِسِعْ'),
    (r'(?<!\S)الفقد(?!\S)', 'الْفَقْدْ'),
    (r'(?<!\S)مبرمج(?!\S)', 'مُبَرْمَجْ'),
    (r'(?<!\S)مخك(?!\S)', 'مُخَّكْ'),
    (r'(?<!\S)السنين(?!\S)', 'السِّنينْ'),
]


def _load_dict(p: Path) -> dict:
    if p.exists():
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
            if isinstance(d, dict):
                return {str(k): str(v) for k, v in d.items()}
        except Exception:
            pass
    return {}


def normalize_egyptian_tts(text: str, extra_map: dict | None = None, project_dir: str | Path | None = None) -> str:
    """Return a phonetically clearer Egyptian string for Chatterbox synthesis."""
    out = text.strip()
    # Normalize spoken digits, symbols, and countdowns before lexicon passes
    out = re.sub(r'(\d+)\s*%', r'\1 في المية', out)
    out = re.sub(r'\b100\b', 'مية', out)
    out = re.sub(r'\b3D\b', 'ثري دي', out, flags=re.IGNORECASE)
    out = re.sub(r'\b2D\b', 'تو دي', out, flags=re.IGNORECASE)
    out = re.sub(r'!{2,}', '!', out)
    out = re.sub(r'؟{2,}', '؟', out)

    home = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
    merged = _load_dict(SKILL_LEXICON)
    merged.update(_load_dict(home / 'phonetics.json'))
    merged.update(_load_dict(home / 'pronunciation_lexicon.json'))
    if project_dir:
        pd = Path(project_dir)
        merged.update(_load_dict(pd / 'phonetics.json'))
        merged.update(_load_dict(pd / 'pronunciation_lexicon.json'))
    if extra_map:
        merged.update(extra_map)
    for src in sorted(merged, key=len, reverse=True):
        out = out.replace(src, merged[src])
    for pat, rep in FUSED_NEGATIVES + SHADDA_FIXES:
        out = re.sub(pat, rep, out)
    # Insert a tiny micro-pause before foreign-sounding multi-word names after "بتاع" when unpunctuated
    out = re.sub(r'\bبتاع\s+(?=[\u0600-\u06FF]{2,}\s+[\u0600-\u06FF]{3,})', 'بتاع، ', out)
    # Add gentle breath comma inside long unpunctuated run-ons (>11 words)
    if len(out.split()) > 11 and '،' not in out:
        out = re.sub(r'\s+(عشان|لأن|فجأة|بس)\s+', r'، \1 ', out, count=1)
    # Replace double comma or trailing ellipsis (`..` / `...`) at line end (prevents Chatterbox EOS repetition)
    out = out.replace('،،', '،')
    out = re.sub(r'\.{2,}\s*$', '.', out)
    out = out.replace('...', '،')
    return out
