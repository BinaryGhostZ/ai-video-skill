"""Egyptian Arabic text preparation for TTS (eg-chatterbox, voicetut, clone:<name>).

Only the SPOKEN text changes; captions (`text` / `caps`) stay as written. Three layers:
  clean_for_tts(text)       always: numbers -> spoken Egyptian, pause marks (.. / ...) -> comma, tidy punctuation
  apply_lexicon(text, ...)  word fixes from, in priority order (later wins):
                              <skill>/assets/pronunciation_lexicon.json   channel defaults
                              ~/.faceless-shorts/pronunciation_lexicon.json (+ legacy phonetics.json)
                              <project>/pronunciation_lexicon.json          (+ legacy phonetics.json)
                              script.json "phonetics"
  finalize_for_model(text)  last step before Chatterbox: its punc_norm() appends "." to anything that doesn't end in
                            . ! ? , (it doesn't know ؟ or ،), which gives a fragment line a falling, final tone.

A line with a hand-written "tts" field gets clean_for_tts + finalize only (no lexicon on top of your own spelling).
Rules for the lexicon: a key may only change HOW a word is said, never WHICH word it is (no synonyms: "قاعدة" also
means "sitting"). Meaning-changing rewrites belong in that line's "tts" field. Test spellings with pron_lab.py.
"""
import json
import os
import re
import unicodedata
from pathlib import Path

SKILL_LEXICON = Path(__file__).resolve().parent.parent / 'assets' / 'pronunciation_lexicon.json'
AR = 'ء-ي'                      # Arabic letters (no harakat)
HARAKAT = re.compile('[ً-ْٰ]')
PUNCT = '\\s،,.؟?!:؛'
L, R = f'(?<![^{PUNCT}])', f'(?![^{PUNCT}])'   # word boundaries that treat punctuation as a boundary too

# ---------- numbers (Egyptian) ----------
ONES = ['صفر', 'واحد', 'اتنين', 'تلاتة', 'أربعة', 'خمسة', 'ستة', 'سبعة', 'تمانية', 'تسعة', 'عشرة',
        'حداشر', 'اتناشر', 'تلتاشر', 'أربعتاشر', 'خمستاشر', 'ستاشر', 'سبعتاشر', 'تمنتاشر', 'تسعتاشر']
TENS = ['', '', 'عشرين', 'تلاتين', 'أربعين', 'خمسين', 'ستين', 'سبعين', 'تمانين', 'تسعين']
HUNDS = ['', 'مية', 'ميتين', 'تلتمية', 'ربعمية', 'خمسمية', 'ستمية', 'سبعمية', 'تمنمية', 'تسعمية']
THOUS = ['', 'ألف', 'ألفين', 'تلات تلاف', 'أربع تلاف', 'خمس تلاف', 'ست تلاف', 'سبع تلاف', 'تمن تلاف', 'تسع تلاف', 'عشر تلاف']


def _lt1000(n):
    h, r = divmod(n, 100)
    if r < 20:
        rest = ONES[r]
    else:
        t, u = divmod(r, 10)
        rest = TENS[t] if u == 0 else f'{ONES[u]} و{TENS[t]}'
    if not h:
        return rest
    return HUNDS[h] if r == 0 else f'{HUNDS[h]} و{rest}'


def speak_number(n: int) -> str:
    """0 -> صفر, 21 -> واحد وعشرين, 350 -> تلتمية وخمسين, 1971 -> ألف وتسعمية وواحد وسبعين, 3000 -> تلات تلاف"""
    if n >= 1_000_000:
        m, r = divmod(n, 1_000_000)
        head = 'مليون' if m == 1 else f'{speak_number(m)} مليون'
    elif n >= 1000:
        m, r = divmod(n, 1000)
        head = THOUS[m] if m < len(THOUS) else f'{speak_number(m)} ألف'
    else:
        return _lt1000(n)
    return head if r == 0 else f'{head} و{speak_number(r)}'


SHORT = {3: 'تلات', 4: 'أربع', 5: 'خمس', 6: 'ست', 7: 'سبع', 8: 'تمن', 9: 'تسع', 10: 'عشر'}   # before a counted noun


def _num(m):
    s, pct, nxt = m.group(1).replace(',', ''), m.group(2), m.group(3) or ''
    if '.' in s:
        a, b = s.split('.', 1)
        half = b.rstrip('0') == '5'
        if half and a == '0':
            out = 'نص'
        else:
            out = f"{speak_number(int(a))} {'ونص' if half else 'فاصلة ' + ' '.join(ONES[int(d)] for d in b)}"
    elif int(s) in SHORT and not pct and nxt and not nxt.startswith(('ال', 'و', 'في', 'من', 'على')):
        out = SHORT[int(s)]                 # "5 ثواني" -> خمس ثواني (but "الساعة 5 الصبح" -> خمسة)
    else:
        out = speak_number(int(s))
    return out + (' في المية' if pct else '')


def spell_numbers(text: str) -> str:
    t = text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٪', '01234567890123456789%'))
    t = re.sub(r'\b3D\b', 'ثري دي', t, flags=re.I)
    t = re.sub(r'\b2D\b', 'تو دي', t, flags=re.I)
    # countdowns: 5-4-3-2-1 · 5..4..3..2..1 · 5 4 3 2 1  -> خمسة، أربعة، تلاتة، اتنين، واحد
    t = re.sub(r'(?<![\d.])\d(?:\s*[-–.\s]\s*\.?\s*\d){2,}(?![\d.])',
               lambda m: '، '.join(ONES[int(d)] for d in re.findall(r'\d', m.group())), t)
    return re.sub(r'(?<![A-Za-z\d])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?:\s*(%))?(?![A-Za-z\d])(?=\s+([ء-ي]+))?', _num, t)


# ---------- punctuation ----------
def clean_for_tts(text: str) -> str:
    t = unicodedata.normalize('NFC', str(text)).strip()
    t = spell_numbers(t)
    t = re.sub(r'(\.{2,}|…)\s*$', '.', t)          # trailing pause marks -> one full stop
    t = re.sub(r'\s*(\.{2,}|…)\s*', '، ', t)        # ".." mid-line = TWO sentence ends to Chatterbox -> comma
    t = re.sub(r'!{2,}', '!', t)
    t = re.sub(r'؟{2,}', '؟', t)
    t = re.sub(r'\s*[،,](\s*[،,])+', '،', t)        # "،،" / ", ،"
    t = re.sub(r'\s+([،,.؟?!:؛])', r'\1', t)
    return re.sub(r'\s{2,}', ' ', t).strip()


def finalize_for_model(text: str) -> str:
    t = text.rstrip()
    if t.endswith('؟'):
        return t[:-1] + '?'
    if t.endswith(('،', '؛', ':')):
        return t[:-1] + ','
    return t


def strip_harakat(text: str) -> str:
    return HARAKAT.sub('', text)


# ---------- lexicon ----------
FUSED_NEGATIVES = {   # Chatterbox swallows the fused negative prefix
    'متستناش': 'ما تستناش', 'متعملش': 'ما تعملش', 'متنساش': 'ما تنساش', 'متروحش': 'ما تروحش',
    'متخافش': 'ما تخافش', 'متقفش': 'ما تقفش', 'مبيحصلش': 'ما بيحصلش', 'مبتنفذوش': 'ما بتنفّذوش',
    'مبتمشيش': 'ما بتمشيش', 'محدش': 'ما حدّش', 'مفيش': 'ما فيش',
}
SHADDA_FIXES = {      # same word, clearer spelling only
    'هتنفذ': 'هتنفّذ', 'تنفذ': 'تنفّذ', 'ينفذ': 'ينفّذ', 'نفذ': 'نفّذ', 'تتحمس': 'تتحمّس', 'متحمس': 'متحمّس',
    'مكسل': 'مكسّل', 'تبطل': 'تبطّل', 'الجد': 'الجَدّ', 'بتتلسع': 'بِتِتْلِسِعْ', 'مبرمج': 'مُبَرْمَجْ',
    'مخك': 'مُخَّكْ', 'السنين': 'السِّنينْ',
}


def _load_dict(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
        return {str(k): str(v) for k, v in d.items() if str(k) != str(v)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_lexicon(extra_map=None, project_dir=None) -> dict:
    home = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
    lex = {**FUSED_NEGATIVES, **SHADDA_FIXES}
    for p in [SKILL_LEXICON, home / 'phonetics.json', home / 'pronunciation_lexicon.json']:
        lex.update(_load_dict(p))
    if project_dir:
        for name in ('phonetics.json', 'pronunciation_lexicon.json'):
            lex.update(_load_dict(Path(project_dir) / name))
    lex.update({str(k): str(v) for k, v in (extra_map or {}).items()})
    return lex


def apply_lexicon(text: str, extra_map=None, project_dir=None) -> str:
    """One pass, longest key first, so a replacement is never re-replaced. A key matches as a whole word, or after
    the clitics و ف + ب ل ك لل ال (so "مخك" also fixes "ومخك", but "نفذ" never touches "منفذ")."""
    lex = load_lexicon(extra_map, project_dir)
    if not lex:
        return text
    keys = sorted(lex, key=len, reverse=True)
    rx = re.compile(f'(?<![{AR}ً-ْ])((?:و|ف)?(?:بال|كال|لل|ال|ب|ل|ك)?)('
                    + '|'.join(re.escape(k) for k in keys) + f')(?![{AR}ً-ْ])')
    return rx.sub(lambda m: m.group(1) + lex[m.group(2)], text)


def normalize_egyptian_tts(text: str, extra_map: dict | None = None, project_dir: str | Path | None = None) -> str:
    """Spoken text for a line without a hand-written "tts" field."""
    out = apply_lexicon(clean_for_tts(text), extra_map, project_dir)
    out = re.sub(r'\bبتاع\s+(?=[؀-ۿ]{2,}\s+[؀-ۿ]{3,})', 'بتاع، ', out)   # pause before a foreign name
    if len(out.split()) > 11 and '،' not in out:                                            # breath in long run-ons
        out = re.sub(r'\s+(عشان|لأن|فجأة|بس)\s+', r'، \1 ', out, count=1)
    return out


if __name__ == '__main__':          # quick check:  python phonetics_ar.py "النص"
    import sys
    for s in sys.argv[1:]:
        print(finalize_for_model(normalize_egyptian_tts(s)))
